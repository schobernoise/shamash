from dataclasses import dataclass, field

import shamash as sh
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import (
    atmospheric,
    photometry,
    stellar,
)
from naturedynamics.biophysics import photosynthesis


# Pipeline after Kiang et al. 2007, Astrobiology 7(1):252-274,
# https://doi.org/10.1089/ast.2006.0108
@dataclass(kw_only=True, repr=False)
class Biosphere(sh.models.Metaphysical):
    parent_moon_or_planet: str = field(
        metadata={
            "required": True,
            "parent_needs": ("parent_star",),
            "description": "Id of the body this biosphere lives on. "
            "Needs the body's parent_star (for spectrum) and, if "
            "present, its Atmosphere's rayleigh_optical_depths.",
        }
    )
    photosynthesis_type: str = field(
        default=sh.utils.enums.PhotosynthesisType.OXYGENIC.value,
        metadata={
            "choices": tuple(
                (kind.value, kind.value) for kind in sh.utils.enums.PhotosynthesisType
            ),
            "description": "\"oxygenic\" or \"anoxygenic\" -- sets the red "
            "limit pigments can usefully absorb (700 nm oxygenic, further "
            "into the near-infrared for anoxygenic). Plain str, not an "
            "Enum field: the loader does no enum coercion, so an "
            "Enum-typed field would stop round-tripping through export.",
        },
    )

    def _red_limit_nm(self) -> float:
        pathway = sh.utils.enums.PhotosynthesisType(self.photosynthesis_type)
        if pathway is sh.utils.enums.PhotosynthesisType.ANOXYGENIC:
            return nd_constants.ANOXYGENIC_RED_LIMIT_NM
        return nd_constants.OXYGENIC_RED_LIMIT_NM

    def _atmosphere(self):
        return sh.god.summons_companion(
            self.parent_moon_or_planet, sh.models.Atmosphere
        )

    def top_of_atmosphere_irradiance(self) -> list[float]:
        body = sh.god.summons(self.parent_moon_or_planet)
        star = sh.god.summons(body.parent_star)
        perihelion, aphelion = body.main_star_apparent_brightness
        return stellar.blackbody_spectrum(
            photometry.visible_wavelengths(), star.temperature, (perihelion + aphelion) / 2.0
        )

    def surface_irradiance(self) -> list[float]:
        wavelengths = photometry.visible_wavelengths()
        top_of_atmosphere = self.top_of_atmosphere_irradiance()
        atmosphere = self._atmosphere()
        if atmosphere is None:
            return top_of_atmosphere

        return [
            irradiance * atmospheric.beer_lambert_transmission(depth)
            for depth, irradiance in zip(
                atmosphere.rayleigh_optical_depths(wavelengths), top_of_atmosphere
            )
        ]

    def surface_photon_flux(self) -> list[float]:
        wavelengths = photometry.visible_wavelengths()
        return [
            photometry.photon_flux_density(wavelength, irradiance)
            for wavelength, irradiance in zip(wavelengths, self.surface_irradiance())
        ]

    def leaf_reflectance(self) -> list[float]:
        return photosynthesis.leaf_reflectance(
            photometry.visible_wavelengths(),
            self._qy_peak_nm(),
            band_width=self._band_width_nm(),
        )

    def _qy_peak_nm(self) -> float:
        return photosynthesis.photon_flux_peak(
            photometry.visible_wavelengths(),
            self.surface_photon_flux(),
            red_limit=self._red_limit_nm(),
        )

    def _band_width_nm(self) -> float:
        return photosynthesis.absorption_band_width(self.photon_availability)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.NM,
        description="Wavelength carrying the most photons at the "
        "surface -- the raw photon peak, before any pathway's red-limit "
        "cap is applied (that's pigment_absorption_peak).",
        sources=(sh.utils.sources.KIANG_2007,),
    )
    def photon_flux_peak(self) -> float:
        peak_nm = photosynthesis.photon_flux_peak(
            photometry.visible_wavelengths(),
            self.surface_photon_flux(),
            red_limit=photometry.CIE_LAMBDA_MAX,
        )
        return peak_nm * 1e-9

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.NM,
        description="Where the plant pigment's main absorption band "
        "(the Qy band) sits -- the photon peak, capped at "
        "photosynthesis_type's red limit. Around cool stars, where the "
        "true peak sits past that limit, this settles at the reddest "
        "wavelength that still drives the reaction.",
        sources=(sh.utils.sources.KIANG_2007,),
    )
    def pigment_absorption_peak(self) -> float:
        return self._qy_peak_nm() * 1e-9

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Harvestable photon supply relative to Earth's full "
        "sun (1.0 = Earth). Below 1.0, pigment bands broaden and foliage "
        "darkens, since scarce photons force absorption across more of "
        "the spectrum. The Earth calibration this pipeline is checked "
        "against: within 5% of the real measured 2000 µmol/m²/s.",
        sources=(sh.utils.sources.KIANG_2007,),
    )
    def photon_availability(self) -> float:
        return (
            photosynthesis.photon_availability(
                photometry.visible_wavelengths(),
                self.surface_photon_flux(),
                red_limit=self._red_limit_nm(),
            )
            / nd_constants.EARTH_PHOTOSYNTHETIC_PHOTON_FLUX
        )

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.NM,
        description="Wavelength where leaf reflectance jumps sharply "
        "past the pigment absorption bands -- the structural feature "
        "real biosignature searches look for, more than the colour "
        "itself.",
        sources=(sh.utils.sources.KIANG_2007,),
    )
    def red_edge_wavelength(self) -> float:
        edge_nm = photosynthesis.red_edge_wavelength(
            self._qy_peak_nm(), self._band_width_nm()
        )
        return edge_nm * 1e-9

    @property
    @sh.utils.PropertyMeta(
        si_unit=None,
        export_unit=None,
        description="Plausible plant colour, von Kries adapted to the "
        "local star -- a white rock reads white, the hue is the leaf's "
        "own rather than the starlight's cast. Earth: #B3F49A. Sweeping "
        "stellar temperature runs red → teal → green (near Sol) → "
        "yellow-green → olive → near-black around the coolest stars.",
        sources=(sh.utils.sources.KIANG_2007,),
    )
    def plant_color(self) -> tuple:
        return photometry.reflectance_to_srgb(
            photometry.visible_wavelengths(),
            self.leaf_reflectance(),
            self.surface_irradiance(),
        )
