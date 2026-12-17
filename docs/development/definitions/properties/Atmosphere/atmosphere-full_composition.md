---
tags:
title: Atmosphere.full_composition (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
`atm_composition` plus the derived nitrogen share, keyed `n_2`, summing to
100%. This is the complete breakdown `atm_molar_mass` mole-fraction-weights
over — kept as a separate property so `atm_composition` itself stays
exactly what the world file declared, without nitrogen quietly appearing
in it.
