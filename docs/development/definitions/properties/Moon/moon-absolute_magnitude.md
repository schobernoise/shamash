---
tags:
title: Moon.absolute_magnitude (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Magnitude-scale brightness of reflected light:

$$
M = M_\odot - 2.5 \log_{10}\left(\frac{L_{\text{reflected}}}{L_\odot}\right)
$$

on the same solar-calibrated scale as `Star.magnitude` (see that page for
the formula's derivation), treating the moon's reflected starlight —
[Bond albedo](https://en.wikipedia.org/wiki/Bond_albedo) times the
incident flux times cross-sectional area — as an effective luminosity. An approximation, not the IAU
H-G system real solar-system bodies are catalogued under — but unlike
`brightness`, this one doesn't depend on `position` and computes a real
number today (Earth's default Moon: ≈ 33.4).
