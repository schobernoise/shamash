# Magnetosphere.stellar_wind_density (computed)

Wind particle density at the body's mean orbital distance, from mass
continuity (`mass_loss_rate` spread over a sphere at that radius, divided
by `wind_velocity`). Solar values give 6.7 particles/cm³ at 1 AU against a
real ~7 — a close match.

Uses the orbit's *mean* distance rather than the (perihelion, aphelion)
pair most other orbital properties carry, matching the same simplifying
choice `Biosphere.surface_irradiance` makes: one magnetosphere per body,
not two.
