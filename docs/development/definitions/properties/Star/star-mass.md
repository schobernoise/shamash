---
tags:
title: Star.mass
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The star's mass, in solar masses (Sol = 1 M☉ = 1.989×10³⁰ kg). This is the
one real input a star needs — `radius`, `luminosity`, `temperature`,
`habitable_zone` and everything else about it are all derived from `mass`
(and `current_age`).

Rough main-sequence mass ranges, from the original spreadsheet:

| Class | Mass range (M☉) |
| --- | --- |
| O | ≥ 16 |
| B | 2.19 – 16 |
| A | 1.44 – 2.19 |
| F | 1.06 – 1.44 |
| G | 0.84 – 1.06 |
| K | 0.47 – 0.84 |
| M | 0.08 – 0.47 |
| L | 0.075 – 0.08 |

Stars between 0.5 and 1.4 M☉ are generally considered suitable for
Earth-like habitability (see `Star.habitable_zone` and
`star_supports_earthlike_life`).

The class boundaries above are a coarse version of the
[Morgan–Keenan](https://en.wikipedia.org/wiki/Stellar_classification)
spectral sequence (O hottest/most massive → M coolest/least massive); see
`Star.star_class` for how this model derives the letter+subclass itself,
from temperature rather than mass directly.

## How it's used here

`luminosity`, `radius` and `max_age` are read from a table of real dwarf stars
by `mass` (see `luminosity`), from 0.075 to 150 M☉. The spreadsheet's ranges
above are coarser than what `star_class` gives. Sol itself lands exactly on
target: 1 L☉, 1 R☉, 5771 K, class G2.9.
