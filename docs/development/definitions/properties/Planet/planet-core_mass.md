---
tags:
title: Planet.core_mass (computed)
cover:
draft: false
updated: 2026-12-11T19:36:42
---
Mass of the metallic core:

$$
M_{\text{core}} = M \cdot \frac{f_{\text{core}}}{100}
$$

Raises `MissingModelDataError` if no core is modelled (any of
`core_mass_fraction`/`core_density`/`core_liquid_fraction` unset).
