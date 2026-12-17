---
tags:
title: Atmosphere.sound_speed (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
[Speed of sound](https://en.wikipedia.org/wiki/Speed_of_sound) at the
surface, at **(perihelion, aphelion)**, from `specific_gas_constant` and a
fixed diatomic [adiabatic index](https://en.wikipedia.org/wiki/Heat_capacity_ratio)
(1.4):

$$
v_{\text{sound}} = \sqrt{\gamma \cdot R_{\text{specific}} \cdot T}
$$

That fixed index is a real limitation: it holds for an N2/O2-dominated
atmosphere like Earth's, but would be wrong for a CO2-dominated one
(Venus-like), since a composition-weighted adiabatic index isn't modelled.
