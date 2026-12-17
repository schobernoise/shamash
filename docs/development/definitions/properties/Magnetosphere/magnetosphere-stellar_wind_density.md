---
tags:
title: Magnetosphere.stellar_wind_density (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Wind particle density at the body's mean orbital distance, from
[mass continuity](https://en.wikipedia.org/wiki/Continuity_equation)
(`mass_loss_rate` spread over a sphere at that radius, divided by
`wind_velocity`):

$$
\rho_{\text{wind}} = \frac{\dot{M}}{4\pi r^{2} v}
$$

A steady, spherically symmetric outflow — the same idealisation behind
the [solar wind's](https://en.wikipedia.org/wiki/Solar_wind) own
1/r² density falloff. Solar values give 6.7 particles/cm³ at 1 AU
against a real ~7 — a close match.

Uses the orbit's *mean* distance rather than the (perihelion, aphelion)
pair most other orbital properties carry, matching the same simplifying
choice `Biosphere.surface_irradiance` makes: one magnetosphere per body,
not two.
