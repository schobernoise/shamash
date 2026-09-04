# Planet.habitability (computed)

Probability (0-1) this planet could host life — a weighted geometric mean
of `habitability_factors`. `atmosphere_present` is the one veto factor
for a Planet (returning a literal 0.0 takes the whole score to zero);
every other factor, including `atmosphere_retention` (built on
`escape_velocity`), is graded and floors above zero instead of decaying
toward nothing the way a raw product would.

**Regression baseline**, reproduced by driving the seed world to each
configuration: Earth **1.000**, Titan 0.177, Mars 0.171, Venus 0.084.
Perturbations stay *graded* rather than binary — 30% O₂ gives 0.962 and
35% gives 0.855, not a sudden flip to zero. If a change makes the
response binary again, the floor or falloff logic is broken, not the
world.

Weights on individual factors are **not tuned**: on every case tested
they move the result by less than 0.01. They exist so a future minor
factor doesn't dilute the major ones, not because any factor's exact
weight was fitted.
