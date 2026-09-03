import math

import shamash as sh


class CelestialService:

    def planet_orbit_generator(
        self,
        parent_planet: str,
        orbit_resonance: float | None = None,
        first_moon_orbit_radius: float | None = None,
        slots: int | None = None,
    ) -> list[sh.models.Orbit]:
        """Generate and register `slots` candidate moon orbits around parent_planet.

        parent_planet: id of the planet these orbits circle.
        orbit_resonance: dimensionless multiplier applied to each
            successive orbit's semi_major_axis (m), e.g. a Laplace-style
            resonance ratio. Defaults to the live `sh.settings.config`
            value -- resolved here, not as a parameter default, since a
            parameter default is frozen at import time and would never see
            a setting edited afterwards.
        first_moon_orbit_radius: semi_major_axis (m) of the first slot.
        slots: number of orbit slots to generate.
        Each Orbit is registered via god.creates(). Returns the created list.
        """
        config = sh.settings.config
        if orbit_resonance is None:
            orbit_resonance = config.default_laplace_resonance_ratio
        if first_moon_orbit_radius is None:
            first_moon_orbit_radius = config.default_first_moon_orbit_radius
        if slots is None:
            slots = config.default_moon_orbit_slots

        orbits = []
        radius = first_moon_orbit_radius
        for _ in range(slots):
            orbit = sh.models.Orbit(
                semi_major_axis=radius,
                eccentricity=0.0,
                inclination=0.0,
                longitude_of_periapsis=0.0,
                parent_celestial_object=parent_planet,
            )
            sh.god.creates(orbit)
            orbits.append(orbit)
            radius *= orbit_resonance
        return orbits

    def create_single_orbit(
        self,
        parent_id: str,
        orbit_id: str,
        semi_major_axis: float,
        eccentricity: float = 0.0,
        inclination: float = 0.0,
        longitude_of_periapsis: float = 0.0,
        strategy: str | None = None,
        orbit_resonance: float | None = None,
    ) -> sh.models.Orbit:
        """Create (or reconcile) one Orbit around `parent_id`.

        Unlike `planet_orbit_generator`/`star_orbit_generator`, this adds a
        single orbit to whatever already exists for the parent, and has an
        opinion about what to do when one already does -- the "warning!"
        cases from the README's collision spec. `strategy` is only
        meaningful once a collision exists; passing it when there is
        nothing to collide with is harmless (it's simply not consulted).

        strategy=None with existing orbits: raises OrbitCollisionError so
            the caller can ask the user, then retry with a strategy.
        strategy="add": create the new orbit alongside whatever exists.
        strategy="reuse_first": overwrite the existing orbit found first
            (README: "wipe and recreate as first orbit with same id") --
            keeps that orbit's own `_id`, not `orbit_id`.
        strategy="regenerate": respace every existing orbit by
            `orbit_resonance`, starting at `semi_major_axis`, reusing each
            orbit's own `_id`. Does not add a new orbit -- "add" already
            covers that.
        """
        if orbit_resonance is None:
            orbit_resonance = sh.settings.config.default_laplace_resonance_ratio

        existing = [
            o
            for o in sh.god.summons_all_of_type(sh.models.Orbit)
            if o.parent_celestial_object == parent_id
        ]

        def _new_orbit() -> sh.models.Orbit:
            orbit = sh.models.Orbit(
                _id=orbit_id,
                semi_major_axis=semi_major_axis,
                eccentricity=eccentricity,
                inclination=inclination,
                longitude_of_periapsis=longitude_of_periapsis,
                parent_celestial_object=parent_id,
            )
            sh.god.creates(orbit)
            return orbit

        if not existing:
            return _new_orbit()

        if strategy is None:
            raise sh.core.exceptions.OrbitCollisionError(
                parent_id, [o._id for o in existing]
            )

        if strategy == "add":
            return _new_orbit()

        if strategy == "reuse_first":
            target = existing[0]
            target.semi_major_axis = semi_major_axis
            target.eccentricity = eccentricity
            target.inclination = inclination
            target.longitude_of_periapsis = longitude_of_periapsis
            return target

        if strategy == "regenerate":
            for i, orbit in enumerate(
                sorted(existing, key=lambda o: o.semi_major_axis)
            ):
                orbit.semi_major_axis = semi_major_axis * orbit_resonance**i
            return existing[0]

        raise ValueError(f"Unknown orbit creation strategy: {strategy!r}")

    def star_orbit_generator(
        self,
        parent_star: str,
        orbit_resonance: float | None = None,
        first_planet_orbit_radius: float | None = None,
        slots: int | None = None,
    ) -> list[sh.models.Orbit]:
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
