---
tags:
title: Magnetosphere.magnetic_pole_offset (input)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The angle, 0–180°, between the north pole of the body's magnetic dipole and
its spin axis. Optional, default 0°: the magnetic poles sit on the
geographic ones.

Earth's is 9.41° in 2020, from the dipole terms of IGRF-13 (Alken et al.
2021, [doi:10.1186/s40623-020-01288-x](https://doi.org/10.1186/s40623-020-01288-x)):
θ = acos(−g₁⁰/B₀) with g₁⁰ = −29404.8, g₁¹ = −1450.9 and h₁¹ = 4652.5 nT.
The coefficients were read from a third-party IGRF implementation, not the
official table.

It decides where `north_magnetic_pole` and `south_magnetic_pole` are, and so
where the `auroral_oval` is drawn on the map.
