# Moon.stable (computed)

Whether the orbit's `aphelion_distance` stays inside `outer_moon_zone` —
the pass/fail check the `orbital_stability` habitability factor is built
on. `False` vetoes `habitability` to 0.0 outright, the same way
`atmosphere_present` does for a Planet.
