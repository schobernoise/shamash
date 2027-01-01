from __future__ import annotations

import dataclasses
from dataclasses import dataclass

import shamash as sh

LOG = sh.utils.decorators.LOG

AREA = "Only inside this area of the body's areas.gpkg; 0 is everywhere."


def setting(
    default,
    description,
    unit=None,
    plausible=None,
    domain=None,
    choices=None,
    presets=None,
):
    declared = {
        sh.utils.decorators.DESCRIPTION_KEY: description,
        sh.utils.decorators.STORED_UNIT_KEY: unit,
        sh.utils.decorators.PLAUSIBLE_KEY: plausible,
        sh.utils.decorators.DOMAIN_KEY: domain,
        sh.utils.decorators.CHOICES_KEY: choices,
        sh.utils.decorators.PRESETS_KEY: presets,
    }
    return dataclasses.field(
        default=default, metadata={k: v for k, v in declared.items() if v is not None}
    )


def area():
    return setting(0, AREA, unit="fid")


@dataclass(frozen=True)
class Camera:
    lat: float = setting(
        0.0,
        "Where the rotation-locked camera sits over the body.",
        unit="°",
        domain=sh.utils.span(-90, 90),
    )
    lon: float = setting(
        0.0,
        "Where the rotation-locked camera sits over the body.",
        unit="°",
        domain=sh.utils.span(-180, 180),
    )
    distance: float = setting(
        3.0,
        "Distance of the camera from the body's centre, in body radii.",
        unit="body radii",
        plausible=sh.utils.span(1.2, 20, scale=LOG),
    )


@dataclass(frozen=True)
class Observer:
    lat: float = setting(
        0.0,
        "Where the observer stands.",
        unit="°",
        domain=sh.utils.span(-90, 90),
    )
    lon: float = setting(
        0.0,
        "Where the observer stands.",
        unit="°",
        domain=sh.utils.span(-180, 180),
    )
    azimuth: float = setting(
        90.0,
        "Where they look, clockwise from north. 90 faces sunrise.",
        unit="°",
        domain=sh.utils.span(0, 360),
    )


@dataclass(frozen=True)
class Tectonics:
    duration: float = setting(
        200.0,
        "How long the plates move until the snapshot being drawn. The plates turn "
        "at constant rates over it, from the start to 0 Ma, and the star ages by as "
        "much.",
        unit="Myr",
        plausible=sh.utils.span(10, 1000, scale=LOG),
    )
    step: float = setting(
        10.0,
        "Time between reconstructed snapshots. Smaller "
        "gives more frames in QGIS and GPlates, not a different present.",
        unit="Myr",
        plausible=sh.utils.span(1, 50),
    )
    seed: int = setting(
        0,
        "Picks one of many plate layouts that generating plates can make from "
        "the same Tectonics. Change it for another layout; the same seed always "
        "gives the same plates.",
    )
    resolution: float = setting(
        1.0,
        "Grid cell size of the generated plates and of the crust that rides on "
        "them. Generating Earth's plates takes about 1 s at 5°, 3 s at 1° and 47 s "
        "at 0.5°; moving its crust through 200 Myr about 40 s at 1° and 3 min at "
        "0.5°.",
        unit="°/cell",
        plausible=sh.utils.span(0.5, 5),
        presets=(0.5, 1.0, 2.0, 4.0, 5.0),
    )
    drawn: int = setting(
        0,
        "When the drawing is: at the start, duration before the snapshot, and the "
        "plates move on from it; or at the end, the snapshot itself, and the plates "
        "are turned back from it for the start (a reverse run). Between the two the "
        "plates leave gaps and overlap where seafloor is born and consumed.",
        choices=((0, "at the start"), (1, "at the end")),
    )


@dataclass(frozen=True)
class Terrain:
    resolution: float = setting(
        0.1,
        "Pixel size of the DEM. Climate, rivers and networks read this DEM, so "
        "a finer one makes them slower too. Earth's takes about 5 s at 1° and "
        "3.5 min at 0.1°; 0.05° has four times the cells of 0.1°.",
        unit="°/px",
        plausible=sh.utils.span(0.05, 1),
        presets=(0.05, 0.1, 0.2, 0.25, 0.5, 1.0),
    )
    seed: int = setting(
        0,
        "Picks the noise that roughens the generated relief and the coast. Same "
        "seed, same mountains.",
    )
    area: int = area()
    continents: int = setting(
        0,
        "Where the land comes from: the latest snapshot's continents at 0 Ma, or "
        "your own drawing in the body's continents.gpkg. Mountains still rise "
        "where the reconstructed plates converge.",
        choices=((0, "reconstructed at 0 Ma"), (1, "drawn in continents.gpkg")),
    )
    fresh: int = setting(
        0,
        "Build on the DEM already there (an area run blends in), or start a new "
        "one.",
        choices=((0, "on the existing topography"), (1, "a new one")),
    )
    clip: int = setting(
        1,
        "For a new DEM with an area: generated terrain only inside it and sea "
        "level outside, or over the whole globe.",
        choices=(
            (1, "only in the area, sea level elsewhere"),
            (0, "over the whole globe"),
        ),
    )


@dataclass(frozen=True)
class Climate:
    resolution: float = setting(
        1.0,
        "Grid cell size of the climate model; the Köppen classes are worked out "
        "per terrain cell from it. Earth's climate takes about 2 s at 5°, 20 s "
        "at 1° and 15 min at 0.25°.",
        unit="°/cell",
        plausible=sh.utils.span(0.25, 5),
        presets=(0.25, 0.5, 1.0, 2.0, 5.0),
    )
    itcz_reach: float = setting(
        1.0,
        "How far the rain belt follows the sun, as a share of the Hadley cell's "
        "width. Lower keeps it near the equator.",
        plausible=sh.utils.span(0.1, 1),
    )
    dry_damping: float = setting(
        0.5,
        "How much hotter dry land runs than wet land; 1.0 turns the feedback " "off.",
        plausible=sh.utils.span(0.2, 1),
    )
    rainfall: float = setting(
        3.7,
        "Global rainfall scale in mm per Earth day. The default 3.7 gives Earth "
        "about 1100 mm a year.",
        unit="mm/day",
        plausible=sh.utils.span(1, 10),
    )
    humidity: float = setting(
        0.8,
        "Relative humidity the moist heat transport assumes. Higher carries "
        "more heat poleward.",
        plausible=sh.utils.span(0.3, 1),
    )
    inland_scale: float = setting(
        3000.0,
        "Distance over which air loses its moisture inland. Shorter gives drier "
        "continental interiors.",
        unit="km",
        plausible=sh.utils.span(500, 10000, scale=LOG),
    )
    mixed_layer: float = setting(
        50.0,
        "Depth of ocean that takes part in the seasonal cycle. Deeper gives "
        "milder seasons by the sea.",
        unit="m",
        plausible=sh.utils.span(10, 200, scale=LOG),
    )


@dataclass(frozen=True)
class Hydrology:
    river_discharge: float = setting(
        50.0,
        "Smallest discharge that is drawn as a river. Lower draws more, smaller "
        "rivers.",
        unit="m³/s",
        plausible=sh.utils.span(10, 5000, scale=LOG),
    )
    area: int = area()


@dataclass(frozen=True)
class Erosion:
    duration: float = setting(
        0.0,
        "How long rivers and glaciers carve the terrain; 0 is off. Each run "
        "starts again from the terrain's DEM, so runs do not stack.",
        unit="Myr",
        plausible=sh.utils.span(0, 10),
    )
    erodibility: float = setting(
        1.0,
        "How easily rock gives way to flowing water; ×1 is the calibrated "
        "default. Higher cuts deeper valleys in the same time.",
        unit="×",
        plausible=sh.utils.span(0.1, 10, scale=LOG),
    )
    deposition: float = setting(
        1.0,
        "How readily carried sediment settles out (G in Yuan et al. 2019's "
        "law). 0 erodes only; higher fills valleys and plains.",
        plausible=sh.utils.span(0, 3),
    )
    glacial: float = setting(
        2.0,
        "How much harder ice erodes than water, as a multiple of erodibility. "
        "0 turns glaciers off.",
        unit="×",
        plausible=sh.utils.span(0, 5),
    )
    steps: int = setting(
        10,
        "Time steps the duration is split into. More is slower and more "
        "accurate; the result depends on it a little.",
        plausible=sh.utils.span(1, 50),
    )
    area: int = area()


@dataclass(frozen=True)
class Deserts:
    area: int = area()


@dataclass(frozen=True)
class Networks:
    cities: int = setting(
        100,
        "How many cities to place, best-suited ground first.",
        plausible=sh.utils.span(1, 1000, scale=LOG),
    )
    largest: float = setting(
        1000000.0,
        "Population of the largest city; the rest follow Zipf's law from it.",
        unit="people",
        plausible=sh.utils.span(1e4, 1e8, scale=LOG),
    )
    zipf: float = setting(
        1.0,
        "Zipf exponent: the r-th city has largest / r^zipf people. 1 is the "
        "classic rank-size rule; higher makes the largest city dominate.",
        plausible=sh.utils.span(0.5, 2),
    )
    spacing: float = setting(
        300.0,
        "Exclusion radius around the largest city, scaled down for smaller "
        "ones, so cities keep their distance.",
        unit="km",
        plausible=sh.utils.span(0, 1000),
    )
    seed: int = setting(
        0,
        "Picks among equally suitable sites. Same seed, same cities.",
    )
    navigable: float = setting(
        500.0,
        "Discharge from which a river carries boats, making routes along it "
        "cheaper.",
        unit="m³/s",
        plausible=sh.utils.span(50, 10000, scale=LOG),
    )
    sea_lanes: int = setting(
        1,
        "Draw shipping routes between ports.",
        choices=((1, "on"), (0, "off")),
    )
    area: int = area()


@dataclass(frozen=True)
class Texture:
    seed: int = setting(
        0,
        "Picks the noise that breaks up the texture's colours. Same seed, same "
        "texture.",
    )
    noise: float = setting(
        0.5,
        "How much the noise varies brightness and dryness. 0 gives flat colour "
        "per climate.",
        domain=sh.utils.span(0, 1),
    )
    shading: float = setting(
        0.6,
        "How strongly the relief is shaded. 0 draws the land flat.",
        domain=sh.utils.span(0, 1),
    )
    azimuth: float = setting(
        315.0,
        "Where the shading's sun stands, clockwise from north. 315 is the "
        "cartographer's usual light from the northwest.",
        unit="°",
        domain=sh.utils.span(0, 360),
    )
    saturation: float = setting(
        0.8,
        "How vivid the colours are, from grey at 0. 0.8 is the palette as drawn.",
        domain=sh.utils.span(0, 1),
    )
    vegetation: int = setting(
        0,
        "The colour of the vegetation: neutral, green as on Earth, or the "
        "plant color of the body's Biosphere. Without a Biosphere it is neutral.",
        choices=((0, "neutral"), (1, "plant color")),
    )


SECTIONS = {
    "camera": Camera,
    "observer": Observer,
    "tectonics": Tectonics,
    "terrain": Terrain,
    "climate": Climate,
    "hydrology": Hydrology,
    "erosion": Erosion,
    "deserts": Deserts,
    "networks": Networks,
    "texture": Texture,
}

SECTION_SOURCES = {
    "tectonics": (
        sh.utils.sources.BIRD_2003,
        sh.utils.sources.GURNIS_1988,
        sh.utils.sources.CORTIAL_2019,
        sh.utils.sources.CLARK_ROYDEN_2000,
        sh.utils.sources.PERLIN_2002,
    ),
    "terrain": (
        sh.utils.sources.HARRIS_2014,
        sh.utils.sources.STEIN_STEIN_1992,
        sh.utils.sources.PERLIN_2002,
        sh.utils.sources.CORTIAL_2019,
        sh.utils.sources.CORDONNIER_2016,
        sh.utils.sources.CORDONNIER_2018,
        sh.utils.sources.CORDONNIER_2019,
        sh.utils.sources.BRAUN_YAMATO_2010,
        sh.utils.sources.GLISOVIC_FORTE_2019,
        sh.utils.sources.CROSBY_FISHWICK_WHITE_2010,
        sh.utils.sources.ENGLAND_ENGDAHL_THATCHER_2004,
        sh.utils.sources.MORGAN_1971,
        sh.utils.sources.ROE_2005,
        sh.utils.sources.FIELDING_1994,
        sh.utils.sources.BRAUN_WILLETT_2013,
    ),
    "climate": (
        sh.utils.sources.HELD_HOU_1980,
        sh.utils.sources.HWANG_FRIERSON_2010,
        sh.utils.sources.ALDUCHOV_ESKRIDGE_1996,
        sh.utils.sources.CAHALAN_COAKLEY_1981,
        sh.utils.sources.WILLIAMS_KASTING_1997,
        sh.utils.sources.KASPI_SHOWMAN_2015,
        sh.utils.sources.HAQQ_MISRA_2026,
        sh.utils.sources.HIBLER_1979,
        sh.utils.sources.WAGNER_EISENMAN_2015,
        sh.utils.sources.FERREIRA_2014,
        sh.utils.sources.STOMMEL_1948,
        sh.utils.sources.PALERME_2014,
        sh.utils.sources.BEHRANGI_2016,
        sh.utils.sources.BECK_2018,
        sh.utils.sources.KOTTEK_2006,
        sh.utils.sources.PEEL_2007,
    ),
    "hydrology": (
        sh.utils.sources.LEHMAN_MULLA_2014,
        sh.utils.sources.CORDONNIER_2019,
        sh.utils.sources.MARK_1984,
        sh.utils.sources.FAIRFIELD_LEYMARIE_1991,
        sh.utils.sources.BARNES_2021,
        sh.utils.sources.STRAHLER_1957,
        sh.utils.sources.FU_1981,
        sh.utils.sources.ZHANG_2004,
    ),
    "erosion": (
        sh.utils.sources.YUAN_2019,
        sh.utils.sources.DAVY_LAGUE_2009,
        sh.utils.sources.BRAUN_WILLETT_2013,
        sh.utils.sources.HERGARTEN_2021,
    ),
    "deserts": (
        sh.utils.sources.FRYBERGER_DEAN_1979,
        sh.utils.sources.RUBIN_HUNTER_1987,
    ),
    "networks": (
        sh.utils.sources.TOBLER_1993,
        sh.utils.sources.DIJKSTRA_1959,
        sh.utils.sources.ZIPF_1946,
        sh.utils.sources.ALTHOFER_1993,
        sh.utils.sources.GABAIX_1999,
        sh.utils.sources.RAMANKUTTY_2002,
    ),
    "texture": (sh.utils.sources.THORNTHWAITE_1948,),
}


def defaults(section: type) -> dict:
    return {f.name: f.default for f in dataclasses.fields(section)}


def setting_field(section: str, key: str) -> dataclasses.Field:
    return next(f for f in dataclasses.fields(SECTIONS[section]) if f.name == key)
