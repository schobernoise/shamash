# Magnetosphere.magnetopause_standoff (computed)

Subsolar magnetopause distance from the body's centre — where the
planet's own dipole magnetic pressure matches `stellar_wind_pressure`.
This is the one genuinely-*derived* boundary in the whole magnetosphere
model; every other distance here (`bow_shock_distance`,
`magnetosheath_thickness`, `magnetotail_length`) hangs off this one as a
fitted empirical multiplier, not a separate calculation.

Earth: 9.6 planetary radii against an observed ~10. Includes the
Chapman-Ferraro factor, which accounts for boundary currents roughly
doubling the effective field — dropping it puts Earth at 7.6 radii
instead.

Compared directly against the body's own `radius` to decide `shielded`.
