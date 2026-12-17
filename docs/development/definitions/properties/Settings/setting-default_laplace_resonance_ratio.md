---
tags:
title: Settings.default_laplace_resonance_ratio
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The spacing multiplier applied to each successive generated orbit's
`semi_major_axis` — a
[Titius–Bode law](https://en.wikipedia.org/wiki/Titius%E2%80%93Bode_law)-style
resonance ratio. Default: **2.0** (each orbit slot sits twice as far out
as the previous one).

The original spreadsheet uses an actual logarithmic Bode's Law spacing,
with a modifier value of **0.3** tuned for our own solar system's
planetary spacing. This app's version is a simpler geometric progression
(`radius *= ratio` per step) rather than a true logarithmic law — the
concept is the same (a single number controlling how tightly-packed
generated orbits are), but the formula and the number that "looks right"
for it are different. Don't port the spreadsheet's 0.3 here directly.

## How it's used here

Consulted by `planet_orbit_generator`/`star_orbit_generator` (bulk
generation) and by `create_single_orbit`'s `"regenerate"` strategy, which
respaces every existing orbit around a parent using this ratio, keeping
each orbit's own id.
