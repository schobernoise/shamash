---
tags:
title: Planet.magnetic_moment (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Dipole moment of the planetary
[dynamo](https://en.wikipedia.org/wiki/Dynamo_theory) — what drives the
whole magnetosphere. A Busse-type scaling law, expressed as a ratio
against Earth's own:

$$
m = m_\oplus \cdot f_{\text{liquid}} \sqrt{\frac{\rho_{\text{core}}}{\rho_{\text{core},\oplus}}}
      \cdot \frac{\omega}{\omega_\oplus} \left(\frac{R_{\text{core}}}{R_{\text{core},\oplus}}\right)^{4}
$$

where $\omega = 2\pi/T_{\text{rotation}}$. Calibrated against Earth:
7.48×10²² A·m² against a real 7.75×10²². Zero if `core_liquid_fraction`
is zero — this is the field that distinguishes a live dynamo from a dead
one, like Venus's.
