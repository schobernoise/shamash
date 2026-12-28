---
tags:
title: Star.max_age (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
How long the star stays on the
[main sequence](https://en.wikipedia.org/wiki/Main_sequence), computed
from `mass` alone:

$$
t_{\mathrm{MS}} = 10^{10}\,\mathrm{yr} \cdot \frac{M/M_\odot}{L_{\mathrm{table}}(M)/L_\odot}
$$

A star's fuel scales with its mass, and it burns it at the rate of its
luminosity, so its life scales as $M/L$; the Sun's 10 billion years set the
scale. $L_{\mathrm{table}}$ is the luminosity at the typical age, before
the brightening (see `luminosity`).

| Mass (M☉) | Lifetime (Gyr) |
| --- | --- |
| 0.0898 | 1402 |
| 0.5 | 123 |
| 1 | 10 |
| 1.5 | 2.7 |
| 7 | 0.030 |

`current_age` must stay below this value: an age past it means the star has
already left the main sequence, which isn't represented in this model.
