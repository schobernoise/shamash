---
tags:
title: Planet.tropic_latitude (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The furthest from the equator the star is ever directly overhead, north and
south. For a tilt $\varepsilon$ up to 90° it is the tilt itself; past 90°
the axis is effectively flipped, so the tropics fold back towards the
equator:

$$
\varphi_{\text{tropic}} = \min(\varepsilon,\; 180^\circ - \varepsilon)
$$

Earth: 23.44°. Venus (177.4°): 2.6°. Uranus (97.8°): 82.2° — further from
the equator than its polar circles, which is what an extreme tilt means.

Raises `MissingModelDataError` if `axial_tilt` is not set.
