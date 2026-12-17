---
tags:
title: Atmosphere.parent_moon_or_planet
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Id of the Planet or Moon this atmosphere wraps. Found the same way in
reverse: `sky_color` on the Planet/Moon panel looks up its atmosphere by
matching this field, not by a link stored on the body itself.

Not marked required in the schema, but every property on this entity
needs it set. An atmosphere attached to a **Moon** also fails —
`temperature` resolves to the parent's `surface_temperature`, and a Moon
has no such property (no `greenhouse_effect` to compute one from).
Nothing in the app attaches an atmosphere to a Moon today for this reason.
