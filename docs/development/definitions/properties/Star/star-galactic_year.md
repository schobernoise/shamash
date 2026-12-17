---
tags:
title: Star.galactic_year (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
How long the star takes to go once around its galaxy's centre, on a circular
orbit at `galactic_radius`:

$$
P = \frac{2\pi R}{v_f}, \qquad v_f = \left(\frac{M}{A}\right)^{1/4}
$$

The speed v_f is the flat rotation speed the baryonic Tully–Fisher relation
gives for the galaxy's mass M, with A = 47 ± 6 M☉ (km/s)⁻⁴ (McGaugh 2012,
[doi:10.1088/0004-6256/143/2/40](https://doi.org/10.1088/0004-6256/143/2/40)).
The relation holds for the whole galaxy, dark matter included, which is why
no halo appears here: a galaxy's rotation is set by its baryons as if the
halo followed them.

For the Sun it gives 189.6 km/s and 265 Myr. The measured speed is about
230 km/s and the year about 230 Myr, because the relation wants the mass of
stars **and gas**, while `Galaxy.mass` holds the stars only. Missing when the
star has no galaxy or no `galactic_radius`.
