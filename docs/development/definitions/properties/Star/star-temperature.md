---
tags:
title: Star.temperature (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The star's effective surface temperature, in kelvin.

**Computed, not an input.** Derived from `luminosity` and `radius` via the
[Stefan–Boltzmann law](https://en.wikipedia.org/wiki/Stefan%E2%80%93Boltzmann_law)
(`effective_temperature`), rearranged to solve for temperature:

$$
L = 4\pi R^{2} \sigma T^{4}
\quad\Longrightarrow\quad
T = \left(\frac{L}{4\pi R^{2}\sigma}\right)^{1/4}
$$

where $\sigma$ is the Stefan–Boltzmann constant. Since both $L$ and $R$
are themselves derived from `mass` (and `current_age`), temperature is
ultimately a function of those two inputs alone.

## How it's used here

`temperature` decides `star_class` (spectral classification, by matching
against `naturedynamics.constants.CLASS_TEMP_RANGES`) and `star_color`
(a blackbody-to-sRGB conversion). Sol lands at 5771 K against a real
5772 K; accuracy degrades toward the ends of the main sequence, following
`radius`'s own accuracy there.
