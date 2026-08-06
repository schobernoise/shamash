import math

from qworldcreator.core.config import settings
from qworldcreator.models.god import god
from qworldcreator.models.stellar.orbit import Orbit


class CelestialService:

    def planet_orbit_generator(
        self,
        parent_planet: str,
        orbit_resonance: float = settings.Config.DEFAULT_LAPLACE_RESONANCE_RATIO,
        first_moon_orbit_radius: float = settings.Config.DEFAULT_FIRST_MOON_ORBIT_RADIUS,
        slots: int = settings.Config.DEFAULT_MOON_ORBIT_SLOTS,
    ) -> list[Orbit]:
        """Generate and register `slots` candidate moon orbits around parent_planet.

        parent_planet: id of the planet these orbits circle.
        orbit_resonance: dimensionless multiplier applied to each
            successive orbit's semi_major_axis (m), e.g. a Laplace-style
            resonance ratio.
        first_moon_orbit_radius: semi_major_axis (m) of the first slot.
        slots: number of orbit slots to generate.
        Each Orbit is registered via god.creates(). Returns the created list.
        """
        orbits = []
        radius = first_moon_orbit_radius
        for _ in range(slots):
            orbit = Orbit(
                semi_major_axis=radius,
                eccentricity=0.0,
                inclination=0.0,
                longitude_of_periapsis=0.0,
                parent_celestial_object=parent_planet,
            )
            god.creates(orbit)
            orbits.append(orbit)
            radius *= orbit_resonance
        return orbits

    def star_orbit_generator(
        self,
        parent_star: str,
        orbit_resonance: float = settings.Config.DEFAULT_LAPLACE_RESONANCE_RATIO,
        first_planet_orbit_radius: float = settings.Config.DEFAULT_FIRST_MOON_ORBIT_RADIUS,
        slots: int = settings.Config.DEFAULT_MOON_ORBIT_SLOTS,
    ) -> list[Orbit]:
        """Generate and register `slots` candidate planet orbits around parent_star.

        Same resonance-spacing approach as planet_orbit_generator, one
        level up (planets around a star rather than moons around a
        planet) — there's no separate spec for this one in the original
        stub, so it deliberately mirrors planet_orbit_generator's shape.
        """
        return self.planet_orbit_generator(
            parent_star, orbit_resonance, first_planet_orbit_radius, slots
        )

    def kelvin_to_rgb(self, kelvin: float) -> tuple[int, int, int]:
        """Approximate (R, G, B) color (each 0-255) for a color temperature.

        kelvin: color temperature in Kelvin.
        """
        temp = kelvin / 100

        # Red
        if temp <= 66:
            red = 255
        else:
            red = temp - 60
            red = 329.698727446 * (red**-0.1332047592)

        # Green
        if temp <= 66:
            green = 99.4708025861 * math.log(temp) - 161.1195681661
        else:
            green = temp - 60
            green = 288.1221695283 * (green**-0.0755148492)

        # Blue
        if temp >= 66:
            blue = 255
        elif temp <= 19:
            blue = 0
        else:
            blue = temp - 10
            blue = 138.5177312231 * math.log(blue) - 305.0447927307

        clamp = lambda x: max(0, min(255, int(x)))
        return clamp(red), clamp(green), clamp(blue)
