import math
from ..constants import *


def angular_diameter(radius, distance):
    """
    Calculate the angular diameter of a body as seen by a distant observer.

    Small-angle approximation (valid for radius << distance, true for any
    astronomical body observed from outside itself).

    Args:
        radius (float): Body radius (m)
        distance (float): Distance from observer to body (m)

    Returns:
        float: Angular diameter (radians)
    """
    return 2 * radius / distance


def inverse_square_flux(luminosity, distance):
    """
    Calculate the radiative flux received at a distance from a source.

    Args:
        luminosity (float): Source luminosity (W)
        distance (float): Distance from source (m)

    Returns:
        float: Flux (W/m²)
    """
    return luminosity / (4 * PI * distance**2)


def absolute_magnitude(luminosity, reference_luminosity, reference_magnitude):
    """
    Calculate absolute magnitude from a luminosity ratio to a reference body.

    Args:
        luminosity (float): Source luminosity (W)
        reference_luminosity (float): Reference body's luminosity (W),
            e.g. SOLAR_LUMINOSITY
        reference_magnitude (float): Reference body's absolute magnitude,
            e.g. SOLAR_ABSOLUTE_MAGNITUDE

    Returns:
        float: Absolute magnitude
    """
    return reference_magnitude - 2.5 * math.log10(luminosity / reference_luminosity)


def apparent_magnitude(magnitude, distance_pc):
    """
    Calculate apparent magnitude from absolute magnitude via the distance modulus.

    Args:
        magnitude (float): Absolute magnitude
        distance_pc (float): Distance from observer (parsecs)

    Returns:
        float: Apparent magnitude
    """
    return magnitude + 5 * math.log10(distance_pc / 10)


def reflected_luminosity(albedo, incident_flux, cross_section_area):
    """
    Calculate the luminosity-equivalent of light a body reflects.

    Args:
        albedo (float): Bond albedo (dimensionless, 0-1)
        incident_flux (float): Flux incident on the body (W/m²)
        cross_section_area (float): Body's cross-sectional area (m²),
            i.e. pi * radius**2 for a sphere

    Returns:
        float: Reflected luminosity (W)
    """
    return albedo * incident_flux * cross_section_area
