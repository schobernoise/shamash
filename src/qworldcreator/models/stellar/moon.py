from dataclasses import dataclass

from omniastro.twobody import Orbit


@dataclass
class Moon:

    @property
    def orbit(self) -> Orbit:
        pass

    @property
    def tidal_forces(self) -> float:
        pass

    @property
    def stable(self) -> bool:
        return self.orbit.apoapsis < 0.5 * self.hill_radius
