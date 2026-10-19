from __future__ import annotations

import math

import shamash as sh

ITERATIONS = 200


class SolveService:
    FREE = {
        "greenhouse_effect": ("planet", (0.05, 1.0)),
        "albedo_bond": ("planet", (0.0, 0.95)),
        "semi_major_axis": ("parent_orbit", (0.1, 10.0)),
        "mass": ("parent_star", (0.25, 4.0)),
    }

    @staticmethod
    def mean_temperature(planet) -> float:
        return sum(planet.surface_temperature) / 2

    def free_entity(self, planet_id: str, free: str):
        if free not in self.FREE:
            raise ValueError(
                "solve can free {}, not {!r}".format(", ".join(self.FREE), free)
            )
        planet = sh.god.summons(planet_id)
        role, _ = self.FREE[free]
        return planet if role == "planet" else sh.god.summons(getattr(planet, role))

    def default_bounds(self, planet_id: str, free: str) -> tuple:
        role, (low, high) = self.FREE[free]
        if role == "planet":
            return low, high
        current = getattr(self.free_entity(planet_id, free), free)
        return low * current, high * current

    def solve(
        self,
        planet_id: str,
        target: float,
        free: str,
        bounds: tuple | None = None,
        tolerance: float = 1e-4,
    ) -> tuple:
        planet = sh.god.summons(planet_id)
        entity = self.free_entity(planet_id, free)
        low, high = bounds or self.default_bounds(planet_id, free)

        def miss(value: float) -> float:
            setattr(entity, free, value)
            return self.mean_temperature(planet) - target

        at_low, at_high = miss(low), miss(high)
        if at_low * at_high > 0:
            raise sh.core.exceptions.TargetUnreachableError(
                free, (low, high), (at_low + target, at_high + target), target
            )
        geometric = low > 0 and high / low > 10
        middle = low
        for _ in range(ITERATIONS):
            middle = math.sqrt(low * high) if geometric else (low + high) / 2
            at_middle = miss(middle)
            if abs(at_middle) < tolerance:
                break
            if at_low * at_middle < 0:
                high = middle
            else:
                low, at_low = middle, at_middle
        else:
            raise RuntimeError(
                "{}: {} did not converge to within {} K in {} steps".format(
                    planet_id, free, tolerance, ITERATIONS
                )
            )
        sh.logger.info(
            "%s: %s %.6g gives a mean of %.2f C",
            planet_id,
            free,
            middle,
            self.mean_temperature(planet) - 273.15,
        )
        return entity._id, free, middle
