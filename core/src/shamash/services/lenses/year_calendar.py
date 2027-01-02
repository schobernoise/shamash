from __future__ import annotations

import math
from fractions import Fraction

from naturedynamics.astrophysics import eclipses, insolation, orbital

import shamash as sh
from shamash.services.lenses.tide_chart import chosen_moon, moons_by_tide, synodic_month

SEASON_LONGITUDES = {
    "spring_equinox": 0.0,
    "summer_solstice": math.pi / 2,
    "autumn_equinox": math.pi,
    "winter_solstice": 3 * math.pi / 2,
}
YEAR_STARTS = {
    "solar": ("winter_solstice", "spring_equinox", "summer_solstice", "autumn_equinox"),
    "lunar": ("nm_winter_solstice", "nm_spring_equinox"),
    "lunisolar": ("nm_winter_solstice", "nm_spring_equinox"),
}
LEAP_DENOMINATOR = 40
MONTHS_WITHOUT_A_MOON = 12
SMALLEST_ECLIPSING_RATIO = 0.5
LAST_YEAR = 9999
MOST_LISTED_MOONS = 400


class Sky:
    def __init__(self, planet, moon) -> None:
        self.planet = planet
        self.moon = moon
        self.orbit = sh.god.summons(planet.parent_orbit)
        self.year = planet.days_per_year
        self.day = self.orbit.orbital_period / self.year
        self.month = synodic_month(planet, moon) / self.day if moon else None
        self.equinox = self._mean_anomaly(0.0)

    def _mean_anomaly(self, longitude: float) -> float:
        e = self.orbit.eccentricity
        anomaly = longitude + math.pi - self.orbit.longitude_of_periapsis
        return orbital.mean_from_eccentric_anomaly(
            orbital.eccentric_from_true_anomaly(anomaly, e), e
        )

    def season(self, key: str) -> float:
        turned = self._mean_anomaly(SEASON_LONGITUDES[key]) - self.equinox
        return (turned / (2 * math.pi)) % 1 * self.year

    def star_longitude(self, t: float) -> float:
        e = self.orbit.eccentricity
        mean = self.equinox + 2 * math.pi * t / self.year
        return insolation.solar_longitude(
            orbital.true_from_eccentric_anomaly(orbital.eccentric_anomaly(mean, e), e),
            self.orbit.longitude_of_periapsis,
        )

    def eclipse_limits(self) -> tuple[float, float]:
        star = sh.god.summons(self.planet.parent_star)
        moon_orbit = sh.god.summons(self.moon.parent_orbit)
        star_radius = sum(star.apparent_size(self.planet._id)) / 4
        moon_radius = self.moon.apparent_size() / 2
        sizes = (
            eclipses.horizontal_parallax(
                self.planet.radius, moon_orbit.semi_major_axis
            ),
            eclipses.horizontal_parallax(
                self.planet.radius, self.orbit.semi_major_axis
            ),
            star_radius,
            moon_radius,
        )
        covers = moon_radius / star_radius >= SMALLEST_ECLIPSING_RATIO
        return (
            eclipses.solar_eclipse_limit(*sizes) if covers else 0.0,
            eclipses.lunar_eclipse_limit(*sizes),
        )

    def moons(self, first: float, limit: float, start: float, span) -> list[dict]:
        orbit = sh.god.summons(self.moon.parent_orbit)
        opposite = math.pi if first else 0.0
        return [
            {
                "day": t - start,
                "eclipse": abs(
                    eclipses.ecliptic_latitude(
                        orbit.inclination,
                        orbit.raan or 0.0,
                        self.star_longitude(t) + opposite,
                    )
                )
                < limit,
            }
            for t in within(first, self.month, *span)
        ]


def within(first: float, period: float, start: float, end: float) -> list[float]:
    low = math.ceil((start - first) / period)
    high = math.ceil((end - first) / period)
    return [first + k * period for k in range(low, high)]


class Calendar:
    def __init__(self, sky: Sky, kind: str, year_start: str) -> None:
        self.sky = sky
        self.kind = kind
        self.season = year_start.removeprefix("nm_")
        season = sky.season(self.season)
        if kind == "solar":
            self.first = round(season)
            self.base = math.floor(sky.year)
            self.fraction = sky.year - self.base
            self.ahead = 0.0
        else:
            self.first = math.ceil(season / sky.month)
            self.ahead = self.first - season / sky.month
            self.months_base = math.floor(sky.year / sky.month)
            self.base = math.floor(self.months_base * sky.month)
            self.fraction = (
                self.months_base * sky.month - self.base
                if kind == "lunar"
                else sky.year / sky.month - self.months_base
            )
        rule = Fraction(self.fraction).limit_denominator(LEAP_DENOMINATOR)
        if rule == 1:
            rule = Fraction(0)
            if kind == "lunisolar":
                self.months_base += 1
            else:
                self.base += 1
        self.leaps, self.years = rule.numerator, rule.denominator
        mean = self.leaps / self.years
        self.mean_year = (
            (self.months_base + mean) * sky.month
            if kind == "lunisolar"
            else self.base + mean
        )

    def leaps_before(self, n: int) -> int:
        return (n - 1) * self.leaps // self.years

    def first_month(self, n: int) -> int:
        leaps = 0
        if self.kind == "lunisolar":
            leaps = math.ceil((n - 1) * self.leaps / self.years - self.ahead)
        return self.first + self.months_base * (n - 1) + leaps

    def start(self, n: int) -> int:
        if self.kind == "solar":
            return self.first + self.base * (n - 1) + self.leaps_before(n)
        return round(self.first_month(n) * self.sky.month)

    def year_of(self, day: float) -> int:
        if not self.start(1) <= day < self.start(LAST_YEAR + 1):
            return 1
        n = math.floor((day - self.start(1)) / self.mean_year) + 1
        n = min(max(n, 1), LAST_YEAR)
        while self.start(n) > day:
            n -= 1
        while self.start(n + 1) <= day:
            n += 1
        return n

    def months(self, n: int) -> list[dict]:
        start, length = self.start(n), self.start(n + 1) - self.start(n)
        if self.kind == "solar":
            count = MONTHS_WITHOUT_A_MOON
            if self.sky.month and 1 <= self.sky.month <= self.sky.year:
                count = round(self.sky.year / self.sky.month)
            count = min(count, self.base)
            edges = [i * self.base // count for i in range(count)] + [length]
        else:
            first, last = self.first_month(n), self.first_month(n + 1)
            edges = [round(k * self.sky.month) - start for k in range(first, last + 1)]
        return [
            {
                "start": a,
                "length": b - a,
                "leap": self.kind == "lunisolar" and i >= self.months_base,
            }
            for i, (a, b) in enumerate(zip(edges, edges[1:]))
        ]

    def leap(self, n: int, months: list[dict]) -> str | None:
        if self.kind == "lunisolar":
            return "leap month" if months[-1]["leap"] else None
        return "leap day" if self.start(n + 1) - self.start(n) > self.base else None


def one_of(planet_id: str, field: str, value: str, choices) -> str:
    if value not in choices:
        raise sh.core.exceptions.InvalidChoiceError(
            "Planet", planet_id, field, value, list(choices)
        )
    return value


def calendar(
    planet_id: str,
    kind: str = "solar",
    year_start: str | None = None,
    moon: str | None = None,
    year: int | None = None,
    moment: float = 0.0,
) -> dict:
    planet = sh.god.summons(planet_id)
    if planet.days_per_year <= 1:
        raise sh.core.exceptions.MissingModelDataError(
            planet_id, ["more than one day a year"], kind="a calendar"
        )
    moons = [m for m, _ in moons_by_tide(planet_id)]
    sky = Sky(planet, chosen_moon(planet_id, moons, moon))
    has_months = sky.month is not None and 1 <= sky.month <= sky.year
    kinds = tuple(YEAR_STARTS) if has_months else ("solar",)
    one_of(planet_id, "calendar type", kind, kinds)
    starts = YEAR_STARTS[kind]
    year_start = one_of(planet_id, "year start", year_start or starts[0], starts)
    cal = Calendar(sky, kind, year_start)
    n = year or cal.year_of(moment / sky.day)
    start, end = cal.start(n), cal.start(n + 1)
    window = (start - 0.5, end - 0.5)
    months = cal.months(n)
    season = sky.season(cal.season)
    solar_limit, lunar_limit = sky.eclipse_limits() if sky.moon else (0.0, 0.0)
    new_moons = sky.moons(0.0, solar_limit, start, window) if sky.moon else []
    full_moons = (
        sky.moons(sky.month / 2, lunar_limit, start, window) if sky.moon else []
    )
    listed = max(len(new_moons), len(full_moons)) <= MOST_LISTED_MOONS
    target = cal.months_base * sky.month if kind == "lunar" else sky.year
    return {
        "year": n,
        "kind": kind,
        "kinds": list(kinds),
        "year_start": year_start,
        "length": end - start,
        "months": months,
        "leap": cal.leap(n, months),
        "seasons": sorted(
            (
                {"key": key, "day": t - start}
                for key in SEASON_LONGITUDES
                for t in within(sky.season(key), sky.year, *window)
            ),
            key=lambda s: s["day"],
        ),
        "new_moons": new_moons if listed else [],
        "full_moons": full_moons if listed else [],
        "sky": {
            "new_moons": len(new_moons),
            "full_moons": len(full_moons),
            "solar_eclipses": sum(m["eclipse"] for m in new_moons),
            "lunar_eclipses": sum(m["eclipse"] for m in full_moons),
        },
        "rule": {
            "leaps": cal.leaps,
            "years": cal.years,
            "mean_year": cal.mean_year,
            "target": target,
            "off_by_one_day_in": (
                1 / abs(cal.mean_year - target) if cal.mean_year != target else None
            ),
        },
        "offset": (start - season + sky.year / 2) % sky.year - sky.year / 2,
        "days_per_year": sky.year,
        "days_per_month": sky.month,
        "moon": sky.moon._id if sky.moon else None,
        "moons": [{"id": m._id, "name": m.name or m._id} for m in moons],
    }
