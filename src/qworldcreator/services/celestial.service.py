class CelestialService:

    # TODO This generator function calculates Moon Orbits around a planet
    # The slots of moon_orbits will be derived from the resonance signature
    def planet_orbit_generator(
        self,
        parent_planet: str,
        orbit_resonance: float = settings.Config.DEFAULT_LAPLACE_RESONANCE_RATIO,
        first_moon_orbit_radius: float = settings.Config.DEFAULT_FIRST_MOON_ORBIT_RADIUS,
    ) -> list[Orbit]:
        pass

    def star_orbit_generator(self) -> list[Orbit]:
        pass

        # TODO: Make colors more accurate (255 nuances or more)

    def kelvin_to_rgb(self, kelvin):
        """Approximate color temperature → RGB."""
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

    return (kelvin_to_rgb,)
