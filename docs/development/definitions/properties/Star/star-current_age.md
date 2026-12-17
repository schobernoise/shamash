---
tags:
title: Star.current_age
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
How far along the star's main-sequence lifetime it is, in billions of
years. Must stay below `max_age` (the star's computed main-sequence
lifetime) — an age past that point means the star has already left the
main sequence, which this model doesn't represent.

## How it's used here

`max_age` comes from `naturedynamics.astrophysics.stellar
.main_sequence_lifetime(mass)`. `current_age` also feeds `luminosity` (via
`stellar_luminosity_by_age`) and the `star_supports_earthlike_life` check,
which requires at least 3.5 billion years for life to plausibly have
evolved.

See [stellar evolution](https://en.wikipedia.org/wiki/Stellar_evolution)
for the broader picture this model simplifies down to a single
mass-and-age pair: a real star's luminosity, radius and temperature all
drift over its main-sequence lifetime as core hydrogen depletes, which is
exactly the "up to 30% brighter by the end of the main sequence" term
`luminosity`'s docs describe (currently suppressed by a unit bug there).
