import math
from ..constants import *

import math


def tidal_range(m, M, r, a):
    """
    Calculate the average equilibrium tidal range induced by one body on another.

    Source: Worldbuilding Pasta, "Hurried Thoughts: Multiple-Moon Tides"
    (https://worldbuildingpasta.blogspot.com/2024/05/hurried-thoughts-multiple-moon-tides.html)

    Args:
        m (float): Mass of the body inducing tides (any unit, so long as M uses the same)
        M (float): Mass of the body receiving tides (same unit as m)
        r (float): Radius of the planet receiving tides (any unit, so long as a uses the same)
        a (float): Distance between the centers of mass of the 2 bodies (same unit as r)

    Returns:
        float: Tidal range h, the difference between lowest and highest points of the
            tidal cycle (same unit as r)
    """
    return (m / M) * (r / a) ** 3 * r


def tidal_period(T_day, T_month):
    """
    Calculate the tidal period: the time between consecutive high tides.

    Days and months can be either sidereal or synodic, as long as both use the same
    standard. Retrograde rotation or orbital motion can be entered as a negative value.

    Source: Worldbuilding Pasta, "Hurried Thoughts: Multiple-Moon Tides"

    Args:
        T_day (float): Day length (any unit, so long as T_month uses the same)
        T_month (float): Month length / orbital period of the tide-inducing body
            (same unit as T_day)

    Returns:
        float: Tidal period T_tide (same unit as T_day and T_month)
    """
    return (T_day * T_month) / (2 * (T_month - T_day))


def tidal_water_level(t, h, T_tide):
    """
    Calculate water level at a given time, approximating the tidal cycle as a sine
    (here, cosine, since t is measured from a high tide) wave.

    Source: Worldbuilding Pasta, "Hurried Thoughts: Multiple-Moon Tides"

    Args:
        t (float): Time after initial high tide (same unit as T_tide)
        h (float): Tidal range (any unit)
        T_tide (float): Tidal period (same unit as t)

    Returns:
        float: Water level relative to average (same unit as h)
    """
    return (h / 2) * math.cos(2 * math.pi * t / T_tide)


def combined_water_level(t, tidal_components):
    """
    Calculate total water level as the sum of multiple overlapping tidal influences
    (e.g. several moons, or a moon and a star).

    Source: Worldbuilding Pasta, "Hurried Thoughts: Multiple-Moon Tides"
    ("The water level at any one time should be simply the sum of these tidal influences.")

    Args:
        t (float): Time after a reference high tide (same unit as each T_tide below)
        tidal_components (list[tuple[float, float]]): List of (h, T_tide) pairs, one
            per tide-inducing body, in the same units used by tidal_water_level

    Returns:
        float: Combined water level relative to average (same unit as the h values)
    """
    return sum(tidal_water_level(t, h, T_tide) for h, T_tide in tidal_components)


def tidal_force(primary_mass, secondary_mass, distance, radius):
    """
    Calculate tidal force gradient.

    Args:
        primary_mass (float): Primary body mass (kg)
        secondary_mass (float): Secondary body mass (kg)
        distance (float): Distance between centers (m)
        radius (float): Radius of affected body (m)

    Returns:
        float: Tidal acceleration gradient (m/s²/m)
    """
    return (2 * GRAVITATIONAL_CONSTANT * primary_mass * radius) / distance**3
