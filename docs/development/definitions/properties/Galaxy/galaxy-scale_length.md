---
tags:
title: Galaxy.scale_length
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The radius over which the surface density of the galaxy's disc falls by a
factor of e. A disc galaxy's stars thin out roughly exponentially with
distance from the centre (Freeman 1970,
[doi:10.1086/150474](https://doi.org/10.1086/150474)):

$$
\Sigma(R) = \frac{M}{2\pi R_d^2}\, e^{-R/R_d}
$$

The Milky Way's thin disc has R_d = 2.6 ± 0.5 kpc (Bland-Hawthorn & Gerhard
2016, [doi:10.1146/annurev-astro-081915-023441](https://doi.org/10.1146/annurev-astro-081915-023441),
as cited by later papers; estimates range from 1.8 to 6 kpc). Optional: only
a star's `local_stellar_surface_density` needs it, and the Galaxy lens draws a
galaxy without one at a fixed 4 kpc.
