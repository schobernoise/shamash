---
tags:
title: Moon.albedo_gemoetric
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
[Geometric albedo](https://en.wikipedia.org/wiki/Geometric_albedo):
reflectivity at zero phase angle (full illumination), the way
solar-system bodies are conventionally tabulated. Our Moon ≈
0.113. Distinct from `albedo_bond`, which is reflectivity averaged across
every phase angle rather than just full illumination.

Not currently read by any calculation on this model — `brightness` and
`absolute_magnitude` both use `albedo_bond` instead. (Field name keeps
the original typo — `gemoetric`, not `geometric` — to match what's
already in `default.yml` and any world file that loaded from it.)
