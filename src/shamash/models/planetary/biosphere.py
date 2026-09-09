from dataclasses import dataclass, field

import shamash as sh
from naturedynamics import constants as nd_constants
from naturedynamics.astrophysics import (
    atmospheric,
    photometry,
    stellar,
)
from naturedynamics.biophysics import photosynthesis


@dataclass(kw_only=True, repr=False)
class Biosphere(sh.models.Metaphysical):
    """Photosynthetic life on a planet, and the colour it would appear.

    Runs the Kiang-style pipeline: stellar spectrum -> atmospheric filtering ->
    photochemical limits -> leaf reflectance -> perceived colour. Every stage is
    coarser than the research-grade version (blackbody rather than a model
    spectrum, Rayleigh scattering only, a two-band pigment rather than PROSPECT),
    so what comes out is a plausibility envelope, not a prediction.
    """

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
            "description": "\"oxygenic\" or \"anoxygenic\" -- sets the red "
            "limit pigments can usefully absorb (700 nm oxygenic, further "
            "into the near-infrared for anoxygenic). Plain str, not an "
            "Enum field: the loader does no enum coercion, so an "
            "Enum-typed field would stop round-tripping through export.",
        },
    )

    def _red_limit_nm(self) -> float:
        """Longest wavelength (nm) this pathway's pigments can usefully absorb.

        A method, not a property: it works in nanometres like the rest of the
        pigment model, and exporting a bare 700.0 next to metre-valued
        wavelengths would be a unit trap. `photosynthesis_type` already
        records which cap is in force.
        """
        pathway = sh.utils.enums.PhotosynthesisType(self.photosynthesis_type)
        if pathway is sh.utils.enums.PhotosynthesisType.ANOXYGENIC:
            return nd_constants.ANOXYGENIC_RED_LIMIT_NM
        return nd_constants.OXYGENIC_RED_LIMIT_NM

    def _atmosphere(self):
        """The Atmosphere wrapping this biosphere's body, or None if airless.

        There is no link field either way, so this matches on the shared parent
        rather than storing a second id that could drift out of agreement.
        """
        return sh.god.summons_companion(
            self.parent_moon_or_planet, sh.models.Atmosphere
        )

    def surface_irradiance(self) -> list[float]:
        """Spectral irradiance (W/m^2/nm) at the surface, across the CIE band.

        Blackbody starlight normalised to the flux the body actually receives,
        then attenuated by Rayleigh scattering. Uses the orbital *mean* flux
        rather than the (perihelion, aphelion) pair the rest of the repo
        carries: plants integrate over a season, and a single colour is the
        question being asked.
        """
        body = sh.god.summons(self.parent_moon_or_planet)
        star = sh.god.summons(body.parent_star)
        perihelion, aphelion = body.main_star_apparent_brightness
        mean_flux = (perihelion + aphelion) / 2.0

        wavelengths = photometry.visible_wavelengths()
        top_of_atmosphere = stellar.blackbody_spectrum(
            wavelengths, star.temperature, mean_flux
        )

        atmosphere = self._atmosphere()
        if atmosphere is None:  # airless body: unfiltered starlight
            return top_of_atmosphere

        # The column is the atmosphere's own optics, so it is built there --
        # `Atmosphere.sky_color` needs the same depths to work out what the
        # beam loses, and two copies of this chain would be two things to
        # keep in step.
        return [
            irradiance * atmospheric.beer_lambert_transmission(depth)
            for depth, irradiance in zip(
                atmosphere.rayleigh_optical_depths(wavelengths), top_of_atmosphere
            )
        ]

    def surface_photon_flux(self) -> list[float]:
        """Photon flux (photons/s/m^2/nm) at the surface.

        Photosynthesis is quantum-driven, so every pigment decision is made on
        this rather than on the energy spectrum.
        """
        wavelengths = photometry.visible_wavelengths()
        return [
            photometry.photon_flux_density(wavelength, irradiance)
            for wavelength, irradiance in zip(wavelengths, self.surface_irradiance())
        ]

    def leaf_reflectance(self) -> list[float]:
        """Reflectance spectrum (0-1) of a leaf adapted to this light."""
        return photosynthesis.leaf_reflectance(
            photometry.visible_wavelengths(),
            self._qy_peak_nm(),
            band_width=self._band_width_nm(),
        )

    def _qy_peak_nm(self) -> float:
        """Qy band centre in **nanometres**, the unit the pigment model works in.

        The exported `pigment_absorption_peak` wraps this in metres, since the
        repo stores every length in SI and converts only at the YAML boundary.
        """
        return photosynthesis.photon_flux_peak(
            photometry.visible_wavelengths(),
            self.surface_photon_flux(),
            red_limit=self._red_limit_nm(),
        )

    def _band_width_nm(self) -> float:
        """Pigment band half-width (nm), broadened by photon scarcity."""
        return photosynthesis.absorption_band_width(self.photon_availability)

    @property
    @sh.utils.PropertyMeta(
        si_unit=sh.utils.units.LengthUnit.M,
        export_unit=sh.utils.units.LengthUnit.NM,
        description="Wavelength carrying the most photons at the "
        "surface -- the raw photon peak, before any pathway's red-limit "
        "cap is applied (that's pigment_absorption_peak).",
    )
    def photon_flux_peak(self) -> float:
        """Wavelength (m) carrying the most photons at the surface."""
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
    )
    def pigment_absorption_peak(self) -> float:
        """Qy band centre (m): the photon peak, capped at the pathway's limit.

        Around cool stars the true peak sits past the limit, so the pigment
        settles at the reddest wavelength that still drives the reaction.
        """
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
    )
    def photon_availability(self) -> float:
        """Harvestable photon supply relative to Earth's full sun.

        Below 1.0 the pigment bands broaden, since scarce photons force
        absorption across more of the spectrum -- which is what darkens
        foliage around cool stars. Dimensionless, so it exports plain.
        """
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
    )
    def red_edge_wavelength(self) -> float:
        """Wavelength (m) where reflectance jumps past the pigment bands.

        The structural feature actually searched for as a biosignature, more
        than the colour itself.
        """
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
    )
    def plant_color(self) -> tuple:
        """Plausible ((r, g, b), "#RRGGBB") colour of this world's plants.

        Von Kries adapted to the local star, so this is what a human standing
        on the surface would see: a white rock reads white, and the hue is the
        leaf's own rather than the starlight's cast.
        """
        return photometry.reflectance_to_srgb(
            photometry.visible_wavelengths(),
            self.leaf_reflectance(),
            self.surface_irradiance(),
        )
