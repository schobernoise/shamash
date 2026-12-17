---
tags:
title: Orbit.parent_celestial_object
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Id of the Star or Planet this orbit circles. Decides:

- The **export unit**: ASol around a Star, km around a Planet.
- Which **collision rules** apply when creating a new orbit here — see
  `CelestialService.create_single_orbit` and the "+ Orbit" button's
  collision dialog (add / reuse first / regenerate, depending on how
  many orbits already exist for this parent).

No default value: an empty id used to load silently and then fail deep
inside `orbital_period`/`v_periapsis` as a missing-entity lookup, so it's
required outright instead.
