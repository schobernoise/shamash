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

# (name, mass in solar masses, effective temperature in K, luminosity in solar
# luminosities, on the main sequence). The Sun: IAU 2015 Resolution B3 nominal
# values, https://arxiv.org/abs/1510.07674. The others from each star's Wikipedia
# infobox (read 2026-11-11), which cites: Proxima Centauri Kervella 2017 (mass),
# Anugu 2026 (T), Pineda 2021 (L); Alpha Centauri A and B Akeson 2021 (mass, L),
# Ebrahimkutty 2026 (T); Sirius A and B Bond 2017 (mass, L; B's T), Davis 2010
# (A's T); Vega Monnier 2012 (polar T); Arcturus Ramirez & Allende Prieto 2011
# (mass, T), Schroder & Cuntz 2007 (L); TRAPPIST-1 Agol 2021 (mass), Picos 2026
# (T), Davoudi 2024 (L). The papers themselves are unread.
STARS = (
    ("Sun", 1.0, 5772.0, 1.0, True),
    ("Proxima Centauri", 0.1221, 2833.0, 0.001567, True),
    ("Alpha Centauri A", 1.0788, 5748.0, 1.5059, True),
    ("Alpha Centauri B", 0.9092, 5154.0, 0.4981, True),
    ("Sirius A", 2.063, 9845.0, 24.74, True),
    ("Vega", 2.15, 10070.0, 47.2, True),
    ("TRAPPIST-1", 0.0898, 2325.0, 5.66e-4, True),
    ("Sirius B", 1.018, 25369.0, 0.02448, False),
    ("Arcturus", 1.08, 4286.0, 170.0, False),
)


def reference_bodies(type_name: str) -> tuple:
    return REFERENCES.get(type_name, ())
