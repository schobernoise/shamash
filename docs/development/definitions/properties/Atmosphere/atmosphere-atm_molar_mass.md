---
tags:
title: Atmosphere.atm_molar_mass (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Mean [molar mass](https://en.wikipedia.org/wiki/Molar_mass),
mole-fraction-weighted over `full_composition` (every declared species
plus the derived nitrogen balance):

$$
\bar{M} = \sum_i x_i M_i
$$

where $x_i$ is species $i$'s mole fraction (its percentage ÷ 100) and
$M_i$ its molar mass, from `naturedynamics.constants.MOLAR_MASSES`. Earth's
composition gives 0.02893 kg/mol against a real dry-air value of 0.02896 —
a close match, since Earth's default composition is close to real dry air
by construction.

Raises `UnknownSpeciesError`, naming every unrecognised key at once, if
`atm_composition` names a species `naturedynamics.constants.MOLAR_MASSES`
doesn't know.

## How it's used here

Feeds `specific_gas_constant`, which in turn feeds `atmospheric_density`
and `sound_speed` — every downstream property that needs to know how
"heavy" this atmosphere's gas mixture is on average.
