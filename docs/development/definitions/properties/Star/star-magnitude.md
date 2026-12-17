---
tags:
title: Star.magnitude (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
(Bolometric) [absolute magnitude](https://en.wikipedia.org/wiki/Absolute_magnitude):
how bright the star would appear if viewed from a standard distance of
10 parsecs away. More negative = brighter. Sol ≈ 4.83.

$$
M = M_\odot - 2.5 \log_{10}\\!\left(\frac{L}{L_\odot}\right)
$$

Uses `naturedynamics.constants.SOLAR_ABSOLUTE_MAGNITUDE` ($M_\odot = 4.83$)
as the fixed calibration point of the (logarithmic, base-100^(1/5))
magnitude scale — a defined reference, not something derivable from other
physical constants.
