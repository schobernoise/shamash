---
tags:
title: Stellar Hierarchy
cover:
draft: false
updated: 2026-12-28T21:00:00
ai-written: true
---


### What it is
- How a world's entities hang together: galaxy → star → planet → moon, each body on its own orbit, with asteroid belts, asteroids and comets around a star and companions (atmosphere, magnetosphere, tectonics, biosphere) on a body.
- Every child names its parent by id in a `parent_*` field; the parent's lists (`Star.planets`, `Planet.moons`) are back-references.
- What may be a parent is declared at the field as a capability (`parent_needs`: what the child reads off its parent), never as a table of types; a type qualifies when it provides all of it.

### Inputs
- The world file's entities and their `parent_*` fields.

### How it works (shamash-core `check_parent`, `legal_parent_types`)
1. Galaxy: no parent. Its `solar_systems` are the stars whose `parent_galaxy` is it; the home galaxy is the one holding the solar systems.
2. Star: `parent_galaxy`, optional (a world without a stellar neighbourhood leaves it out); a star's galaxy cannot change yet. A world may hold several stars, each its own solar system.
3. Planet: `parent_star` (a Star) and `parent_orbit` (its own Orbit around that star).
4. Moon: `parent_planet` (a Planet) and `parent_orbit` (its Orbit around that planet).
5. Orbit: `parent_celestial_object`, the body it circles; it needs the parent's `mass`. Around a Star distances export in AU, around a Planet in km.
6. Asteroid belt: `parent_star` (a Star); one per star, and only with a gas giant (a planet of at least 10 Earth masses); its edges are the innermost gas giant's 4:1 and 2:1 mean-motion resonances.
7. Asteroid: `parent_asteroid_belt`; its semi-major axis must lie between the belt's edges when created or set.
8. Comet: `parent_star`; listed in the star's asteroid belt when it has one, else in the Solar system lens.
9. Companions (Atmosphere, Magnetosphere, Tectonics, Biosphere): `parent_moon_or_planet`; each resolves to Planet today (Atmosphere needs `surface_temperature`, Tectonics the core and the star, Biosphere and Magnetosphere the `parent_star`).
10. The Kuiper belt is not an entity: it is a Star readout, the outermost gas giant's 2:3 and 1:2 resonances.
11. Deleting an entity that others name as parent is refused (`EntityHasDependentsError`).

### Output
- Parent rules as the code resolves them (`legal_parent_types`, run 2026-12-11): Planet → Star; Moon → Planet; AsteroidBelt → Star; Asteroid → AsteroidBelt; Comet → Star; Star → Galaxy (optional); Atmosphere, Magnetosphere, Tectonics → Planet.
- Orbit-related readouts: a moon's stable zone runs from the Roche limit, 2.44 R_planet (ρ_planet/ρ_moon)^1/3, to half the planet's Hill radius at its perihelion; `Moon.stable` checks that the moon clears the planet's surface at its perihelion and stays inside the outer edge at its aphelion; inside the Roche limit it still counts as stable, as Phobos does.

### Numbers
- Sol: frost line 2.7 AU (Hayashi 1981); asteroid belt 2.06–3.28 AU from Jupiter at 5.2026 AU; Kuiper belt 39.4–47.7 AU from Neptune at 30.07 AU; conservative habitable zone 0.951–1.677 AU (Kopparapu et al. 2014).
- The seed Earth at 20 Earth masses gives a belt of 0.397–0.630 AU (a test).
- Comet defaults are Halley's: perihelion 0.586 AU, e 0.967, a period of 74.9 years here.
- The Sun's place in a Milky Way-like galaxy: 8.178 kpc from the centre, azimuth 180°, 20.8 pc above the mid-plane; its galactic year reads 264.9 Myr against a measured ≈ 230 Myr.

### Limits
- The capability match admits more than the intended types: run on 2026-12-11, `Orbit.parent_celestial_object` also accepts Asteroid, Galaxy and Moon (anything with a mass), `parent_orbit` of a Planet or Moon also accepts Asteroid and Comet (anything with a semi-major axis), and `Biosphere.parent_moon_or_planet` also accepts AsteroidBelt and Comet (anything with a `parent_star`).
- A Moon cannot hold companions today: it has no `surface_temperature`, core fields or `parent_star`; the day it gains one, the rule widens with no table to edit.
- A belt that moves after an asteroid was placed (its gas giant changed) leaves the asteroid outside; `in_belt` reports it, and loading does not check it.
- `Star.planets` and `Star.orbits` are informational only; `Planet.moons` is not, since the tidal forces sum over it.

### Where the facts come from
- `core/CLAUDE.md`: *Creating entities* (parent capabilities), *`Galaxy` and the stellar neighbourhood*, *A star's place in its galaxy*, *Asteroid belts, asteroids, comets*, the model notes on `Moon.outer_moon_zone`.
- `core/src/shamash/models/stellar/` (`star.py`, `planet.py`, `moon.py`, `orbit.py`, `asteroid_belt.py`, `comet.py`, `galaxy.py`) and `core/src/shamash/services/create/service.py`, run with the core venv.
- Property pages under `docs/development/definitions/properties/` (Star, Moon, AsteroidBelt, Comet).

Properties and sources: [[star-asteroid_belt|asteroid_belt]], [[star-kuiper_belt|kuiper_belt]], [[moon-inner_moon_zone|inner_moon_zone]], [[moon-outer_moon_zone|outer_moon_zone]], [[stellar-objects|stellar objects]].
