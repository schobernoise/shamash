---
tags:
title: Biosphere.parent_moon_or_planet
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Id of the Planet or Moon this biosphere lives on. Needs the body's
`parent_star` (for the illuminating spectrum) and, if the body has one,
its `Atmosphere`'s `rayleigh_optical_depths` to filter the light on the
way down. An airless body gets unfiltered starlight instead.
