---
tags:
title: Magnetosphere.magnetopause_standoff (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Subsolar [magnetopause](https://en.wikipedia.org/wiki/Magnetopause)
distance from the body's centre — where the planet's own dipole magnetic
pressure matches `stellar_wind_pressure`:

$$
R_{\text{mp}} = R_{\text{body}} \left(\frac{(k \cdot B_{\text{surf}})^{2} / (2\mu_0)}{P_{\text{ram}}}\right)^{1/6}
$$

where $k$ is the Chapman-Ferraro factor (boundary currents roughly
doubling the effective field — dropping it puts Earth at 7.6 radii
instead of 9.5) and $\mu_0$ the vacuum permeability. This is the one
genuinely-*derived* boundary in the whole magnetosphere model; every
other distance here (`bow_shock_distance`, `magnetosheath_thickness`,
`magnetotail_length`) hangs off this one as a fitted empirical
multiplier, not a separate calculation.

Earth: 9.5 planetary radii against an observed ~10.

Compared directly against the body's own `radius` to decide `shielded`.
