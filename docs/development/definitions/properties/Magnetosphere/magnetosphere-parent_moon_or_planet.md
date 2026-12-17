---
tags:
title: Magnetosphere.parent_moon_or_planet
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Id of the Planet or Moon this magnetosphere shields. The dynamo itself
lives on the body (`Planet.magnetic_moment` and its core fields); this
entity is only the external structure that follows from balancing that
field against the star's wind.

Needs the body's `parent_star` and that star's `mass_loss_rate`/
`wind_velocity`. A Moon parent (no `parent_star`) raises `AttributeError`;
a star with no wind data raises `MissingModelDataError` naming both
missing fields.
