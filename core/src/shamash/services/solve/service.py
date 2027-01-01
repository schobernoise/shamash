from __future__ import annotations

from naturedynamics.geophysics import energy_balance

import shamash as sh

RUNS = 30
TOLERANCE = 0.05
SETTLED = 0.01
NARROWEST = 1e-4


class SolveService:
    FREE = {
        "albedo_bond": ("planet", (0.0, 0.95)),
        "semi_major_axis": ("parent_orbit", (0.1, 10.0)),
        "mass": ("parent_star", (0.25, 4.0)),
    }

    @staticmethod
    def mean_temperature(planet) -> float:
        return sh.utils.units.convert(
            sh.services.lenses.climate(planet._id)["global_mean"],
            sh.utils.units.TemperatureUnit.C,
            sh.utils.units.TemperatureUnit.K,
        )

    def free_entity(self, planet_id: str, free: str):
        if free not in self.FREE:
            raise ValueError(
                "solve can free {}, not {!r}".format(", ".join(self.FREE), free)
            )
        planet = sh.god.summons(planet_id)
        if not isinstance(planet, sh.models.Planet):
            raise ValueError(
                "solve takes a Planet, {} is a {}".format(
                    planet_id, type(planet).__name__
                )
            )
        role, _ = self.FREE[free]
        return planet if role == "planet" else sh.god.summons(getattr(planet, role))

    def default_bounds(self, planet_id: str, free: str) -> tuple:
        role, (low, high) = self.FREE[free]
        current = getattr(self.free_entity(planet_id, free), free)
        if role != "planet":
            return low * current, high * current
        if sh.god.summons_companion(planet_id, sh.models.Atmosphere):
            high = energy_balance.ICE_ALBEDO
        return low, max(high, current)

    @staticmethod
    def first_guess(free: str, value: float, mean: float, target: float) -> float:
        light = (target / mean) ** 4
        return {
            "albedo_bond": 1 - (1 - value) * light,
            "semi_major_axis": value * light**-0.5,
            "mass": value * light**0.25,
        }[free]

    def nearest(
        self,
        planet_id: str,
        target: float,
        free: str,
        bounds: tuple | None = None,
        runs: int = RUNS,
        tolerance: float = TOLERANCE,
    ) -> tuple:
        planet = sh.god.summons(planet_id)
        entity = self.free_entity(planet_id, free)
        low, high = sorted(bounds or self.default_bounds(planet_id, free))
        present, rotation = getattr(entity, free), planet.rotation_period
        locked = planet.always_faces_star()

        def place(value: float) -> None:
            setattr(entity, free, value)
            if locked:
                year = sh.god.summons(planet.parent_orbit).orbital_period
                planet.rotation_period = rotation if value == present else year

        def miss(value: float) -> float:
            place(value)
            return self.mean_temperature(planet) - target

        start = before = min(max(present, low), high)
        misses = {start: miss(start)}
        value = self.first_guess(free, start, misses[start] + target, target)
        width = float("inf")
        while len(misses) < runs and min(map(abs, misses.values())) > tolerance:
            value = min(max(value, low), high)
            if value in misses:
                break
            misses[value] = miss(value)
            change = misses[value] - misses[before]
            following = (
                value - misses[value] * (value - before) / change
                if abs(change) > SETTLED
                else (high if value > before else low)
            )
            tried = sorted(misses)
            crossings = [
                pair
                for pair in zip(tried, tried[1:])
                if (misses[pair[0]] < 0) != (misses[pair[1]] < 0)
            ]
            if crossings:
                left, right = crossings[0]
                if right - left < NARROWEST * right:
                    break
                if not left < following < right or right - left > width / 2:
                    following = (left + right) / 2
                width = right - left
            before, value = value, following
        best = min(misses, key=lambda v: abs(misses[v]))
        gained = abs(misses[start]) - abs(misses[best])
        if abs(misses[best]) > tolerance >= gained:
            best = start
        place(best)
        return entity._id, best, {v: m + target for v, m in misses.items()}

    def solve(
        self,
        planet_id: str,
        target: float,
        free: str,
        bounds: tuple | None = None,
        tolerance: float = TOLERANCE,
    ) -> tuple:
        if not target > 0:
            raise ValueError("a mean must be above 0 K, not {} K".format(target))
        entity_id, value, means = self.nearest(
            planet_id, target, free, bounds, tolerance=tolerance
        )
        if abs(means[value] - target) > tolerance:
            raise sh.core.exceptions.TargetUnreachableError(free, means, target)
        sh.logger.info(
            "%s: %s %.6g gives a mean of %.2f C",
            planet_id,
            free,
            value,
            means[value] - 273.15,
        )
        return entity_id, free, value
