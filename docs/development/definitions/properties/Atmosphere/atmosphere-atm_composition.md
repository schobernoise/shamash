---
tags:
title: Atmosphere.atm_composition
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Species percentages (not fractions) of the atmosphere, e.g.
`{o_2: 20.95, co_2: 0.04, ar: 0.93, water_vapor: 0.4}`. Every key must be
known to `naturedynamics.constants.MOLAR_MASSES`, or `atm_molar_mass`
raises `UnknownSpeciesError` naming every unrecognised one at once.

**Nitrogen is deliberately absent from this field.** It's the balance the
rest of the composition leaves over from 100% (see `nitrogen`), not a
directly measured share — matching the original spreadsheet's own
convention, where the N2 fraction is computed from the oxygen fraction
rather than typed in.

From the spreadsheet, safe [partial-pressure](https://en.wikipedia.org/wiki/Partial_pressure)
ranges for a habitable Earth-like world: O₂ between 0.16 and 0.5 atm, CO₂
under 0.02 atm (ideally under 0.005), argon under 1.6 atm, nitrogen under
3 atm — all of which depend on `atmospheric_pressure` too, since a
partial pressure is this percentage times the total. `habitability` scores
oxygen that way, and carbon dioxide by its percentage alone.
