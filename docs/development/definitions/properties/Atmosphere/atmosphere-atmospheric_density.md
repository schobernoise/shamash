---
tags:
title: Atmosphere.atmospheric_density (computed)
cover:
draft: false
updated: 2026-12-11T19:36:42
---
Surface air density at **(perihelion, aphelion)**, via the
[ideal gas law](https://en.wikipedia.org/wiki/Ideal_gas_law) applied to
`atmospheric_pressure` and `specific_gas_constant`:

$$
\rho = \frac{P}{R_{\text{specific}} \cdot T}
$$

Earth ≈ 1.2 kg/m³. From the spreadsheet: a denser atmosphere makes both
natural and mechanical flight easier.

A surface value only — there's no altitude profile here, so this doesn't
thin out with height the way a real atmosphere does.
