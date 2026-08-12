import math
from ..constants import *
from ..data.CIE_CMF import CIE_1931_CMF

CIE_LAMBDA_MIN = 380.0  # nm
CIE_LAMBDA_MAX = 780.0  # nm
CIE_LAMBDA_STEP = 1.0  # nm


def _planck(wavelength_nm: float, temperature: float) -> float:
    """Spectral radiance of a blackbody at a given wavelength (nm) and temp (K)."""
    lam = wavelength_nm * 1e-9
    a = 2.0 * PLANCK_CONSTANT * SPEED_OF_LIGHT**2 / lam**5
    b = PLANCK_CONSTANT * SPEED_OF_LIGHT / (lam * BOLTZMANN_CONSTANT * temperature)
    if b > 700:  # guard against exp() overflow at very low T
        return 0.0
    return a / (math.exp(b) - 1.0)


def _cie_xyz_bar(w: float) -> tuple[float, float, float]:
    """CIE 1931 CMF values at an arbitrary wavelength, linearly interpolated."""
    if w < CIE_LAMBDA_MIN or w > CIE_LAMBDA_MAX:
        return 0.0, 0.0, 0.0

    pos = (w - CIE_LAMBDA_MIN) / CIE_LAMBDA_STEP
    i = int(pos)
    if i >= len(CIE_1931_CMF) - 1:
        return CIE_1931_CMF[-1]

    f = pos - i
    if f == 0.0:  # exact table hit, no interpolation needed
        return CIE_1931_CMF[i]

    lo = CIE_1931_CMF[i]
    hi = CIE_1931_CMF[i + 1]
    return (
        lo[0] + (hi[0] - lo[0]) * f,
        lo[1] + (hi[1] - lo[1]) * f,
        lo[2] + (hi[2] - lo[2]) * f,
    )


def _srgb_gamma(c: float) -> float:
    """Linear light -> sRGB transfer function."""
    if c <= 0.0031308:
        return 12.92 * c
    return 1.055 * (c ** (1 / 2.4)) - 0.055


def perceived_color(temperature, step_nm=1.0):
    """
    Convert a blackbody temperature (K) to its perceived color.

    Args:
        temperature: Effective temperature in Kelvin (> 0).
        step_nm: Integration step across the visible band. 1.0 nm hits every
                 table row exactly; raise to 5.0 for ~5x speed.

    Returns:
        ((r, g, b), "#RRGGBB") with channels as ints 0-255.
    """

    if temperature <= 0:
        raise ValueError("Temperature must be greater than 0 K")

    X = Y = Z = 0.0
    steps = int((CIE_LAMBDA_MAX - CIE_LAMBDA_MIN) / step_nm) + 1
    for n in range(steps):
        w = CIE_LAMBDA_MIN + n * step_nm
        radiance = _planck(w, temperature)
        xb, yb, zb = _cie_xyz_bar(w)
        X += radiance * xb
        Y += radiance * yb
        Z += radiance * zb

    total = X + Y + Z
    if total <= 0:
        return (0, 0, 0), "#000000"

    # Normalize to chromaticity -- we want hue, not absolute brightness
    X /= total
    Y /= total
    Z /= total

    # CIE XYZ -> linear sRGB (D65)
    r = 3.2404542 * X - 1.5371385 * Y - 0.4985314 * Z
    g = -0.9692660 * X + 1.8760108 * Y + 0.0415560 * Z
    b = 0.0556434 * X - 0.2040259 * Y + 1.0572252 * Z

    # Out-of-gamut colors get desaturated toward white rather than clipped
    lowest = min(r, g, b)
    if lowest < 0:
        r -= lowest
        g -= lowest
        b -= lowest

    # Scale to full brightness
    highest = max(r, g, b)
    if highest > 0:
        r /= highest
        g /= highest
        b /= highest

    rgb = tuple(max(0, min(255, round(_srgb_gamma(c) * 255))) for c in (r, g, b))
    return rgb, "#{:02X}{:02X}{:02X}".format(*rgb)


def stellar_luminosity(mass, temperature, radius):
    """
    Calculate stellar luminosity using Stefan-Boltzmann law.

    Args:
        mass (float): Stellar mass (kg)
        temperature (float): Surface temperature (K)
        radius (float): Stellar radius (m)

    Returns:
        float: Luminosity (W)
    """
    surface_area = 4 * PI * radius**2
    return STEFAN_BOLTZMANN_CONSTANT * surface_area * temperature**4


def stellar_luminosity_by_age(mass: float, age: float) -> float:
    """
    Estimate luminosity (W) from mass (kg) and age (years),
    via the mass-luminosity relation with a simple age brightening term.
    """
    mass_solar = mass / SOLAR_MASS
    base_luminosity = SOLAR_LUMINOSITY * mass_solar**3.5

    ms_lifetime = main_sequence_lifetime(mass_solar)
    age_fraction = min(age / ms_lifetime, 1.0)  # clamp at 1.0 = end of MS life
    brightening = 1 + 0.3 * age_fraction  # up to ~30% brighter by MS end

    return base_luminosity * brightening


def effective_temperature(luminosity: float, radius: float) -> float:
    """Effective (surface) temperature (K) via inverse Stefan-Boltzmann."""
    surface_area = 4 * PI * radius**2
    return (luminosity / (STEFAN_BOLTZMANN_CONSTANT * surface_area)) ** 0.25


def stellar_radius(mass, temperature, luminosity):
    """
    Calculate stellar radius from luminosity and temperature.

    Args:
        mass (float): Stellar mass (kg)
        temperature (float): Surface temperature (K)
        luminosity (float): Luminosity (W)

    Returns:
        float: Stellar radius (m)
    """
    return math.sqrt(luminosity / (4 * PI * STEFAN_BOLTZMANN_CONSTANT * temperature**4))


def main_sequence_lifetime(mass):
    """
    Estimate main sequence lifetime using mass-luminosity relation.

    Args:
        mass (float): Stellar mass (kg)

    Returns:
        float: Main sequence lifetime (years)
    """
    mass_solar = mass / SOLAR_MASS
    # Approximate formula: t ~ M/L ~ M^(-2.5) for M > 0.43 M_sun
    if mass_solar > 0.43:
        lifetime_ratio = mass_solar ** (-2.5)
    else:
        # Lower mass stars have longer lifetimes
        lifetime_ratio = mass_solar ** (-1.0)

    solar_lifetime = 10e9  # years
    return lifetime_ratio * solar_lifetime


def eddington_luminosity(mass):
    """
    Calculate Eddington luminosity limit.

    Args:
        mass (float): Object mass (kg)

    Returns:
        float: Eddington luminosity (W)
    """
    return (
        4 * PI * GRAVITATIONAL_CONSTANT * mass * PROTON_MASS * SPEED_OF_LIGHT
    ) / THOMSON_CROSS_SECTION


def schwarzschild_radius(mass):
    """
    Calculate Schwarzschild radius (event horizon).

    Args:
        mass (float): Object mass (kg)

    Returns:
        float: Schwarzschild radius (m)
    """
    return (2 * GRAVITATIONAL_CONSTANT * mass) / SPEED_OF_LIGHT**2


def virial_temperature(mass, radius):
    """
    Calculate virial temperature for gravitationally bound system.

    Args:
        mass (float): Total mass (kg)
        radius (float): System radius (m)

    Returns:
        float: Virial temperature (K)
    """
    return (GRAVITATIONAL_CONSTANT * mass * PROTON_MASS) / (
        2 * BOLTZMANN_CONSTANT * radius
    )


def jeans_mass(temperature, density):
    """
    Calculate Jeans mass for gravitational instability.

    Args:
        temperature (float): Temperature (K)
        density (float): Density (kg/m³)

    Returns:
        float: Jeans mass (kg)
    """
    jeans_length = math.sqrt(
        (15 * BOLTZMANN_CONSTANT * temperature)
        / (4 * PI * GRAVITATIONAL_CONSTANT * PROTON_MASS * density)
    )
    return (PI / 6) * density * jeans_length**3


def chandrasekhar_mass():
    """
    Calculate Chandrasekhar mass limit for white dwarfs.

    Returns:
        float: Chandrasekhar mass (kg)
    """
    # Approximate value: 1.4 solar masses
    return 1.4 * SOLAR_MASS


def stellar_surface_gravity(mass, radius):
    """
    Calculate surface gravitational acceleration.

    Args:
        mass (float): Stellar mass (kg)
        radius (float): Stellar radius (m)

    Returns:
        float: Surface gravity (m/s²)
    """
    return GRAVITATIONAL_CONSTANT * mass / radius**2


def stellar_escape_velocity(mass, radius):
    """
    Calculate escape velocity from stellar surface.

    Args:
        mass (float): Stellar mass (kg)
        radius (float): Stellar radius (m)

    Returns:
        float: Escape velocity (m/s)
    """
    return math.sqrt(2 * GRAVITATIONAL_CONSTANT * mass / radius)


def perihelion_distance(a, e):
    """
    Calculate the perihelion distance: the closest point in an orbit to the
    body being orbited (in German, "Perihel-Entfernung").

    Args:
        a (float): Semi-major axis of the orbit (any unit)
        e (float): Orbital eccentricity (dimensionless, 0 = circular)

    Returns:
        float: Perihelion distance q (same unit as a)
    """
    return a * (1 - e)


def aphelion_distance(a, e):
    """
    Calculate the aphelion distance: the farthest point in an orbit from the
    body being orbited (in German, "Aphel-Entfernung").

    Args:
        a (float): Semi-major axis of the orbit (any unit)
        e (float): Orbital eccentricity (dimensionless, 0 = circular)

    Returns:
        float: Aphelion distance Q (same unit as a)
    """
    return a * (1 + e)
