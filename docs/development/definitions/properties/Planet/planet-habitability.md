---
tags:
title: Planet.habitability (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Probability (0-1) this planet could host life — a weighted
[geometric mean](https://en.wikipedia.org/wiki/Geometric_mean) of
`habitability_factors`:

$$
H = \exp\left(\frac{\sum_i w_i \ln s_i}{\sum_i w_i}\right)
$$

`solid_surface` (0 for a gas giant, 10 Earth masses and more) and
`atmosphere_present` are the veto factors for a Planet (a literal 0.0 takes
the whole score to zero); every other factor, including
`atmosphere_retention` (built on `escape_velocity`), is graded and floors
above zero instead of decaying toward nothing the way a raw product
would. This is explicitly an **educated guess, not a calculation** — the
weights and tolerance curves encode a worldbuilding judgement, not a
first-principles derivation.

**Regression baseline**, the seed Earth turned into each world: Earth
**1.000**, Mars 0.270, Titan 0.112, Venus 0.070, a gas giant 0.
Perturbations stay *graded* rather than binary — 30% O₂ gives 0.962 and
35% gives 0.855, not a sudden flip to zero. If a change makes the
response binary again, the floor or falloff logic is broken, not the
world.

Weights on individual factors are **not tuned**: on every case tested
they move the result by less than 0.01. They exist so a future minor
factor doesn't dilute the major ones, not because any factor's exact
weight was fitted.
