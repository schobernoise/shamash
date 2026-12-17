---
tags:
title: Star.core_temperature (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Core temperature via the [virial theorem](https://en.wikipedia.org/wiki/Virial_theorem),
from `mass` and (computed) `radius`:

$$
T_{\mathrm{core}} = \frac{G M m_p}{2 k_B R}
$$

where $m_p$ is the proton mass. This is the standard order-of-magnitude
estimate for the core temperature of a gravitationally self-bound gas
sphere — treating the star as a uniform-density ball of ideal gas in
gravitational/thermal equilibrium, rather than solving the real
hydrostatic structure equations (which would need a density and pressure
*profile*, not just mass and radius). A leaf value — nothing downstream
(`luminosity`, `magnitude`, `habitable_zone`) actually consumes it, unlike
almost everything else this model computes. Sol reads 1.155×10⁷ K against
a real core temperature of ~1.57×10⁷ K, the gap being exactly what that
simplification costs.
