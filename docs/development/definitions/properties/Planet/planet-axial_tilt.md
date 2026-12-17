---
tags:
title: Planet.axial_tilt
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Obliquity: the angle between the planet's rotation axis and the pole of its
orbit, 0-180°. Earth's is 23.44°. Above 90° the planet rotates backwards
relative to its orbit — Venus sits at about 177°, Uranus at about 98°.

Optional. A world file without it still loads and every other property
works; `tropic_latitude` and `polar_circle_latitude` raise
`MissingModelDataError`, and a map template is drawn without its tropics
and polar circles.

Stored in radians, written in degrees.
