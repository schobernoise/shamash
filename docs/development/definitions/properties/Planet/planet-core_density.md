---
tags:
title: Planet.core_density
cover:
draft: false
updated: 2026-12-11T19:36:42
---
Density of the core material. Earth ≈ 10,900 kg/m³ (iron-nickel).
Together with `core_mass`, gives `core_radius`; `mantle_density` is then
derived from those two as a consistency check rather than a separate
input — an implausible core shows up there as an absurd mantle.

Optional, like `core_mass_fraction`/`core_liquid_fraction` — see that
page for why the whole trio is optional by design.
