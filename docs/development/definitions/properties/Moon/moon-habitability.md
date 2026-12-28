---
tags:
title: Moon.habitability (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Probability (0-1) this moon could host life — a weighted
[geometric mean](https://en.wikipedia.org/wiki/Geometric_mean) of
`habitability_factors`:

$$
H = \exp\left(\frac{\sum_i w_i \ln s_i}{\sum_i w_i}\right)
$$

over each factor's score $s_i$ and weight $w_i$. A veto factor at zero
(`atmosphere_present`, `solid_surface`, or `orbital_stability`, the moon-only
one built on `stable`) takes the whole score to zero; otherwise mediocre factors give
a mediocre score rather than decaying toward nothing the way a raw
product would — the reason a geometric mean was chosen over a plain
average or product in the first place. This is explicitly an
**educated guess, not a calculation**: the weights and tolerance curves
behind each factor encode a worldbuilding judgement of what "habitable"
looks like, not a derivation from first principles.

The regression baseline: **our own Moon scores 0.000** — vetoed by
`atmosphere_present`, and it would fail `atmosphere_retention` anyway at
a 2.4 km/s escape velocity, too low to hold onto a real atmosphere.

Uses the same mechanism as `Planet.habitability`, but a Moon and a Planet
don't share every factor: a Moon has no `surface_temperature` (no factor
there), but does have `stable`/`orbital_stability`, which a Planet
doesn't.
