from __future__ import annotations

import math

from naturedynamics.astrophysics import tidal

import shamash as sh

SAMPLES_PER_TIDE = 24
FEWEST_SAMPLES = 200
MOST_SHOWN = 200
MOST_SEARCHED = 4000


def moons_by_tide(planet_id: str) -> list[tuple]:
    planet = sh.god.summons(planet_id)
    moons = [
        m
        for m in sh.god.summons_all_of_type(sh.models.Moon)
        if m.parent_planet == planet_id
    ]
    ranges = [
        tidal.tidal_range(
            m.mass,
            planet.mass,
            planet.radius,
            sh.god.summons(m.parent_orbit).semi_major_axis,
        )
        for m in moons
    ]
    return sorted(zip(moons, ranges), key=lambda pair: -pair[1])


def chosen_moon(planet_id: str, moons: list, moon_id: str | None):
    if moon_id is None:
        return moons[0] if moons else None
    for moon in moons:
        if moon._id == moon_id:
            return moon
    raise sh.core.exceptions.MissingModelDataError(
        planet_id, ["a moon {}".format(moon_id)], kind="moons"
    )


def synodic_month(planet, moon) -> float:
    return sh.god.summons(planet.parent_orbit).orbital_period / moon.months_per_year


def levels_at(
    times: list[float], start: float, height: float, turns: float
) -> list[float]:
    phase = math.fmod(start, 1 / turns) * turns if turns else 0.0
    return [tidal.tidal_level(height, 2 * math.pi * (phase + turns * t)) for t in times]


def turning_points(times: list[float], levels: list[float]) -> list[dict]:
    step = times[1] - times[0]
    found = []
    for before, level, after, at in zip(levels, levels[1:], levels[2:], times[1:]):
        if before < level >= after or before > level <= after:
            shift = (before - after) / (2 * (before - 2 * level + after))
            found.append(
                {
                    "time": at + shift * step,
                    "level": level - (before - after) * shift / 4,
                    "high": level > before,
                }
            )
    return found


def water(raisers: list[tuple], start: float, span: float, tides: float) -> tuple:
    count = max(FEWEST_SAMPLES, math.ceil(tides * SAMPLES_PER_TIDE))
    times = [span * i / count for i in range(-1, count + 2)]
    levels = [levels_at(times, start, height, turns) for _, height, turns in raisers]
    total = [sum(column) for column in zip(*levels)]
    return times, levels, total, turning_points(times, total)


def tides(planet_id: str, moon: str | None = None, moment: float = 0.0) -> dict:
    planet = sh.god.summons(planet_id)
    year = sh.god.summons(planet.parent_orbit).orbital_period
    star = sh.god.summons(planet.parent_star)
    locked = planet.always_faces_star()
    day = None if locked else year / planet.days_per_year
    spin = 1 / planet.signed_rotation()
    star_range = tidal.tidal_range(
        star.mass,
        planet.mass,
        planet.radius,
        sh.god.summons(planet.parent_orbit).semi_major_axis,
    )
    moons = moons_by_tide(planet_id)
    chosen = chosen_moon(planet_id, [m for m, _ in moons], moon)
    raisers = [(m, height, spin - 1 / m.signed_month()) for m, height in moons]
    raisers.append((star, star_range, 0.0 if locked else spin - 1 / year))
    periods = [1 / abs(2 * turns) if turns else None for _, _, turns in raisers]

    month = synodic_month(planet, chosen) if chosen else None
    span = month or day or year
    if day and month:
        span = month * math.ceil(day / month)
    shortest = min((p for p in periods if p), default=span)
    shown = min(span, MOST_SHOWN * shortest)
    start = math.floor(moment / shown) * shown
    times, levels, total, extremes = water(raisers, start, shown, shown / shortest)
    whole = extremes
    if shown < span:
        reach = min(span, MOST_SEARCHED * shortest)
        whole = water(
            raisers, math.floor(moment / span) * span, reach, reach / shortest
        )[3]
    swings = [abs(b["level"] - a["level"]) for a, b in zip(whole, whole[1:])]
    return {
        "start": start,
        "span": shown,
        "moment": moment - start,
        "local_day": day,
        "first_midnight": -start % day if day else None,
        "month": month,
        "moon": chosen._id if chosen else None,
        "moons": [{"id": m._id, "name": m.name or m._id} for m, _ in moons],
        "times": times[1:-1],
        "total": total[1:-1],
        "bodies": [
            {
                "id": body._id,
                "name": body.name or body._id,
                "range": height,
                "period": period,
                "levels": level[1:-1],
            }
            for (body, height, _), period, level in zip(raisers, periods, levels)
        ],
        "extremes": extremes,
        "spring": max(swings) if swings else None,
        "neap": min(swings) if swings and month else None,
    }
