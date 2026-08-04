
# TODO: Make colors more accurate (255 nuances or more)
def kelvin_to_rgb(kelvin):
        """Approximate color temperature → RGB."""
        temp = kelvin / 100

        # Red
        if temp <= 66:
            red = 255
        else:
            red = temp - 60
            red = 329.698727446 * (red ** -0.1332047592)

        # Green
        if temp <= 66:
            green = 99.4708025861 * math.log(temp) - 161.1195681661
        else:
            green = temp - 60
            green = 288.1221695283 * (green ** -0.0755148492)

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


