---
tags:
title: Star.asteroid_belt (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The (inner, outer) edges of the system's asteroid belt, in AU, cleared and
corralled by its innermost gas giant.

## How it's computed

A gas giant is a planet of this star with a mass of at least 10 Earth
masses. That is roughly the critical core mass past which a protoplanet's
envelope collapses onto it and a giant forms (Mizuno 1980, *Prog. Theor.
Phys.* 64, 544, [doi:10.1143/PTP.64.544](https://doi.org/10.1143/PTP.64.544);
2–12 Earth masses with the envelope's opacity). The innermost one, by its
orbit's `semi_major_axis` *a*, shepherds the belt.

The edges are its interior 4:1 and 2:1 mean-motion resonances: orbits that
go round four times, or twice, for each orbit of the giant. Kepler's third
law, with the same central mass, puts an orbit of period ratio *k* at

$$
a_k = a \cdot k^{2/3}, \qquad k = \tfrac14 \text{ and } \tfrac12
$$

Jupiter at 5.2026 AU gives 2.065–3.277 AU. The real belt's inner edge is the
4:1 Kirkwood gap at 2.06 AU, and the Hecuba gap at the 2:1 resonance, 3.27 AU,
marks its outer edge. Artifexian's spreadsheet uses the same two resonances.

A star with no planet of 10 Earth masses has no value here: the key is left
out of the export rather than guessed.
