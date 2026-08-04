"""Physical constants shared by the model layer's calculation() methods.

Computed once via astropy so calculation() bodies can work with plain
floats (as required by Variable.args) without repeatedly building and
converting astropy Quantities for the same conversion factors.
"""
from astropy import units as u
from astropy.constants import G as _G

G_SI = _G.to(u.m**3 / (u.kg * u.s**2)).value
AU_M = (1 * u.AU).to(u.m).value
AU_KM = AU_M / 1000.0
MSOL_KG = (1 * u.Msun).to(u.kg).value
MEARTH_KG = (1 * u.Mearth).to(u.kg).value
REARTH_M = (1 * u.Rearth).to(u.m).value
EARTH_SURFACE_G = 9.80665  # m/s^2 — matches orbital_mechanics.py's EARTH_G
