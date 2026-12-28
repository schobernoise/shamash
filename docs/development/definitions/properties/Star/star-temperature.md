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
ultimately a function of those two inputs. It does not change with age:
a star that brightens grows by the same measure (see `radius`).

## How it's used here

`temperature` decides `star_class` (spectral classification, by matching
against `naturedynamics.constants.CLASS_TEMP_RANGES`) and `star_color`
(a blackbody-to-sRGB conversion). Sol lands at 5771 K against a real
5772 K; a star of 0.5 M☉ reads 3663 K, one of 0.0898 M☉ (TRAPPIST-1's mass)
2653 K.
