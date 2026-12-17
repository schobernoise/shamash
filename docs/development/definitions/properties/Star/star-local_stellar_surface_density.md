---
tags:
title: Star.local_stellar_surface_density (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
How much mass in stars lies above and below each square parsec of the
galaxy's disc where the star is, in M☉/pc², from an exponential disc
(Freeman 1970, [doi:10.1086/150474](https://doi.org/10.1086/150474)):

$$
\Sigma(R) = \frac{M}{2\pi R_d^2}\, e^{-R/R_d}
$$

with the galaxy's `mass` and `scale_length` and the star's `galactic_radius`.
It measures how crowded the star's surroundings are: a denser disc means more
close stellar encounters and more star formation nearby.

For the Sun it gives 61.6 M☉/pc². Measurements give about 33 (McKee, Parravano
& Hollenbach 2015, unverified here): the whole galaxy's mass is put into one
disc, bulge and bar included, and the scale length is uncertain by ±0.5 kpc,
which alone moves the value by about a factor of two. Missing without the
galaxy's scale length or the star's radius.
