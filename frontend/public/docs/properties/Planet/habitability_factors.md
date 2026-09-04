# Planet.habitability_factors (computed)

Every applicable habitability factor's individual score (0-1), by name —
what `habitability`'s geometric mean is built from. Includes a
`surface_temperature` factor that Moon doesn't have (a Moon has no such
property), and lacks the `orbital_stability` factor a Moon does have (a
Planet is never itself unstable in the way a moon's orbit can be).

Only `atmosphere_present` can veto a Planet's score to 0.0 outright —
every other factor, including `atmosphere_retention` (built on
`escape_velocity`), scores gradedly and clamps above a small floor so
nothing decays all the way to zero on its own.
