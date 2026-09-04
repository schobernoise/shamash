# Moon.habitability (computed)

Probability (0-1) this moon could host life — a weighted geometric mean
of `habitability_factors`. A veto factor at zero (`atmosphere_present` or
`orbital_stability`, the moon-only one built on `stable`) takes the whole
score to zero; otherwise mediocre factors give a mediocre score rather
than decaying toward nothing the way a raw product would.

The regression baseline: **our own Moon scores 0.000** — vetoed by
`atmosphere_present`, and it would fail `atmosphere_retention` anyway at
a 2.4 km/s escape velocity, too low to hold onto a real atmosphere.

Uses the same mechanism as `Planet.habitability`, but a Moon and a Planet
don't share every factor: a Moon has no `surface_temperature` (no factor
there), but does have `stable`/`orbital_stability`, which a Planet
doesn't.
