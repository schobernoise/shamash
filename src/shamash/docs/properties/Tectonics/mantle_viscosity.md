# Tectonics.mantle_viscosity

The convecting mantle's mean viscosity, in Pa·s. Earth's is about 1e21
(from post-glacial rebound and geoid studies). A runnier mantle convects
faster at the same heat, a stiffer one slower; it enters the
`rayleigh_number` directly and the `mantle_temperature_contrast` as its
fourth root. Default: Earth's.
