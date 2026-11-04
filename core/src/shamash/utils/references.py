# NASA Planetary Fact Sheet, https://nssdc.gsfc.nasa.gov/planetary/factsheet/ (mass in 10^24 kg, density in kg/m3; read 2026-11-04)
PLANETS = (
    ("Mercury", 0.330e24, 5429.0),
    ("Venus", 4.87e24, 5243.0),
    ("Earth", 5.97e24, 5514.0),
    ("Mars", 0.642e24, 3934.0),
    ("Jupiter", 1898e24, 1326.0),
    ("Saturn", 568e24, 687.0),
    ("Uranus", 86.8e24, 1270.0),
    ("Neptune", 102e24, 1638.0),
)
# The Moon: the Planetary Fact Sheet above; Io, Europa, Ganymede, Callisto: https://nssdc.gsfc.nasa.gov/planetary/factsheet/joviansatfact.html;
# Titan: https://nssdc.gsfc.nasa.gov/planetary/factsheet/saturniansatfact.html (mass in 10^20 kg, mean density in kg/m3; read 2026-11-04)
MOONS = (
    ("Moon", 0.073e24, 3340.0),
    ("Io", 893.2e20, 3530.0),
    ("Europa", 480.0e20, 3010.0),
    ("Ganymede", 1481.9e20, 1940.0),
    ("Callisto", 1075.9e20, 1830.0),
    ("Titan", 1345.5e20, 1880.0),
)
REFERENCES = {"Planet": PLANETS, "Moon": MOONS}


def reference_bodies(type_name: str) -> tuple:
    return REFERENCES.get(type_name, ())
