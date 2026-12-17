---
tags:
title: Star.kuiper_belt (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The (inner, outer) edges of the system's Kuiper belt, in AU, corralled by its
outermost gas giant.

## How it's computed

Gas giants are chosen as in `asteroid_belt`: planets of this star with at
least 10 Earth masses. Here the outermost one, at `semi_major_axis` *a*,
counts.

The edges are its exterior 2:3 and 1:2 mean-motion resonances: orbits that
go round twice for every three orbits of the giant, or once for every two.
By Kepler's third law,

$$
a_k = a \cdot k^{2/3}, \qquad k = \tfrac32 \text{ and } 2
$$

Neptune at 30.07 AU gives 39.40–47.73 AU. That is the classical Kuiper belt,
from Pluto's 2:3 resonance to the 1:2 resonance where the belt's dense part
ends. Scattered objects reach far beyond it. Artifexian's spreadsheet uses
the same two resonances.

A star with no planet of 10 Earth masses has no value here, as for
`asteroid_belt`.
