---
tags:
title: Tectonics.parent_moon_or_planet
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Id of the Planet whose mantle this describes. Needs the body's core
(`core_mass_fraction`, `core_density`): the mantle runs from the surface
down to `core_radius`, and its density is the body's `mantle_density`. And
it needs the body's `parent_star`, whose `current_age` is the body's age,
which sets how much radioactive heat is left. A Moon carries no core
fields, so it is refused.
