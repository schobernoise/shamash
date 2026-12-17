---
tags:
title: Star.radius (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The star's radius, in solar radii (Sol = 1 R☉ = 695,700 km).

**Computed, not an input.** In the original spreadsheet you'd type this in
directly. Here it's derived from `mass` alone, via Artifexian's simplified
[main-sequence](https://en.wikipedia.org/wiki/Main_sequence) relation:

$$
\frac{R}{R_\odot} = \left(\frac{M}{M_\odot}\right)^{k}, \qquad
k = \begin{cases} 0.8 & M < M_\odot \\\\ 0.57 & M \ge M_\odot \end{cases}
$$

This is a deliberately simplified fit (credited to the worldbuilding
channel Artifexian, not a peer-reviewed derivation) standing in for the
real mass–radius relation, which isn't a clean single power law across the
whole main sequence — it steepens for the outer convective envelopes of
low-mass stars and flattens for radiative, luminosity-driven high-mass
ones. The break at exactly 1 M☉ is this model's simplification of that
real, gradual change in behaviour.

That's a ratio in, ratio out relation — the mass is divided by the solar
mass first, and the result multiplied by the solar radius, so a value
handed in as kilograms rather than solar masses would silently blow up
(this was a real bug here early on: a radius of ~10¹⁷ "meters", a
temperature of 0.35 K, and a `star_class` that raised outright).

## Accuracy

Sol lands almost exactly on target: 1.000 R☉. The relation loosens toward
the ends of the main sequence — a 0.5 M☉ star at 4.6 Gyr gives 4044 K against a real
~3800 K — because it's a deliberately simplified model, not a bug.
