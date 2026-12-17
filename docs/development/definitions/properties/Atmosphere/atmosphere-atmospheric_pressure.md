---
tags:
title: Atmosphere.atmospheric_pressure
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Surface [atmospheric pressure](https://en.wikipedia.org/wiki/Atmospheric_pressure).
Earth = 1 atm (101,325 Pa).

For a habitable Earth-like world, this trades off directly against
`atm_composition`'s oxygen share — more O₂ needs a lower total pressure
to keep its own partial pressure survivable. From the spreadsheet:

| O₂ share | Safe total pressure |
| --- | --- |
| 10% | 0.75 – 3.40 atm |
| 20% | 0.48 – 2.72 atm |
| 30% | 0.34 – 1.84 atm |
| 50% | 0.23 – 1.09 atm |
| 100% | 0.14 – 0.61 atm |

No default value — a placeholder here would load silently and quietly
corrupt `atmospheric_density`, so it's required with nothing to fall back
on.
