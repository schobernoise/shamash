---
tags:
title: Planet.albedo_bond
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
[Bond albedo](https://en.wikipedia.org/wiki/Bond_albedo): the fraction of
incoming starlight the planet reflects back to space, on a scale of 0 to
1.

- 0 = a perfect absorber — the planet absorbs 100% of the radiation it
  receives.
- 1 = a perfect reflector — the planet reflects 100% of the radiation it
  receives.

Reference values, from the original spreadsheet:

| Body | Bond albedo |
| --- | --- |
| Mercury | 0.088 |
| Venus | 0.76 |
| Earth | 0.306 |
| Moon | 0.136 |
| Jupiter | 0.503 |
| Saturn | 0.342 |
| Uranus | 0.3 |
| Neptune | 0.29 |

## How it's used here

`albedo_bond` feeds `surface_temperature` directly: a higher albedo
reflects more incoming flux and cools the equilibrium temperature, all
else equal.
