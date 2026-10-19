import math

import numpy

from orogen import climate
from orogen.grid import Grid, read_asc

FU_OMEGA = 2.6
HOT_MONTH = 26.5
HOT_MONTH_PET = 135.0
EARTH_YEAR_DAYS = 365.25


def coarse_index(fine: Grid, coarse: Grid) -> numpy.ndarray:
    rows = numpy.minimum(
        (numpy.arange(fine.height) * fine.resolution / coarse.resolution).astype(int),
        coarse.height - 1,
    )
    cols = numpy.minimum(
        (numpy.arange(fine.width) * fine.resolution / coarse.resolution).astype(int),
        coarse.width - 1,
    )
    return (rows[:, None] * coarse.width + cols[None, :]).ravel()


def downscaled(climate_dir, heights: numpy.ndarray, grid: Grid, planet: dict) -> dict:
    fields = {
        name: read_asc(climate_dir / "{}.asc".format(name))
        for name in (
            "temperature_mean_c",
            "temperature_warmest_c",
            "temperature_coldest_c",
            "precipitation_mm",
        )
    }
    coarse = Grid(fields["precipitation_mm"][1])
    land_share, land_height = climate.regrid(heights, coarse)
    coarse_land = (
        land_share >= 0.5 if planet["ocean"] else numpy.ones_like(land_share, bool)
    )
    modelled = numpy.where(coarse_land, land_height, 0.0).ravel()
    index = coarse_index(grid, coarse)
    lapse = climate.LAPSE_SHARE * planet["gravity"] / planet["heat_capacity"]
    climb = lapse * (numpy.maximum(heights.ravel(), 0) - modelled[index])
    found = {
        name: numpy.nan_to_num(values.ravel()[index])
        for name, (values, _) in fields.items()
    }
    for name in (
        "temperature_mean_c",
        "temperature_warmest_c",
        "temperature_coldest_c",
    ):
        found[name] = found[name] - climb
    return found


# Thornthwaite 1948, "An approach toward a rational classification of
# climate", Geographical Review 38:55-94: a 12-month year swinging between the
# coldest and warmest month, 30-day months of 12-hour days, and every month at
# or above 26.5 C at the 13.5 cm his nomogram's lines all meet at.
def monthly_temperatures(mean, warmest, coldest) -> numpy.ndarray:
    phase = numpy.cos(2 * math.pi * (numpy.arange(12) + 0.5) / 12)[:, None]
    return mean[None, :] + (warmest - coldest)[None, :] / 2 * phase


def potential_evaporation(mean, warmest, coldest) -> numpy.ndarray:
    months = monthly_temperatures(mean, warmest, coldest)
    warm = numpy.maximum(months, 0)
    index = ((warm / 5) ** 1.514).sum(axis=0)
    exponent = 6.75e-7 * index**3 - 7.71e-5 * index**2 + 1.792e-2 * index + 0.49239
    with numpy.errstate(divide="ignore", invalid="ignore"):
        monthly = 16 * (10 * warm / index) ** exponent
    monthly = numpy.where(months >= HOT_MONTH, HOT_MONTH_PET, numpy.nan_to_num(monthly))
    monthly = numpy.where(months > 0, monthly, 0)
    return monthly.sum(axis=0) * EARTH_YEAR_DAYS / 360


# Fu's form of the Budyko curve (Fu 1981, Scientia Atmospherica Sinica 5:23-31),
# omega 2.6 reproducing Budyko's own (Zhang et al. 2004,
# https://doi.org/10.1029/2003WR002710).
def evaporation(precipitation, potential) -> numpy.ndarray:
    with numpy.errstate(divide="ignore", invalid="ignore"):
        aridity = numpy.where(precipitation > 0, potential / precipitation, 0)
    share = 1 + aridity - (1 + aridity**FU_OMEGA) ** (1 / FU_OMEGA)
    return precipitation * share
