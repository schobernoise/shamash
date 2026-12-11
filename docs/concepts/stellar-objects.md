---
tags:
title: Stellar Objects
cover:
draft: true
updated: 2026-12-07T01:13:41
---
Stellar Objects are all objects that 

## Facts

### What it is
- The app's top bar lists a solar system's stellar objects (labelled "Stellar objects"): the star, its planets, each planet's moons, and its asteroid belts.
- Each is an entity in the project's `world.yml`, with a type: `Star`, `Planet`, `Moon`, `AsteroidBelt`.
- Other entities of the world: `Galaxy`, `Orbit`, `Asteroid`, `Comet`, and the morphological objects (`Atmosphere`, `Biosphere`, `Magnetosphere`, `Tectonics`).
- A star belongs to a galaxy (`parent_galaxy`); a planet to a star (`parent_star`) and an orbit; a moon to a planet (`parent_planet`) and an orbit; an asteroid belt to a star.

### Where it appears in the app
- The top bar: the solar system chooser (with **New solar system…**), then the bodies; hovering a body unfolds its morphological objects.
- In φ the star is hidden from the bodies, since only planets and moons have maps.
- The **+** at the end of the bodies adds a planet or a moon ("new Planet", "new Moon of Earth"), or an asteroid belt once the star has a gas giant (at least 10 Earth masses).
- Asteroids are added on the belt's page; comets on the belt's page or in the Solar system lens (**Add comet**, on Halley's orbit).

### How it relates
- Attached traits: [[concepts/morphological-objects|morphological objects]].
- Time: all bodies of a star share one moment and the star's age ([[concepts/epoch|Epoch]], [[concepts/geological-timeline|geological timeline]]).
- Seen together: [[concepts/system-lenses|system lenses]]; one by one: [[concepts/sigma-parameters-view|Σ]].
- Fields and computed properties: [[development/definitions/properties/index|Properties]].

### Details
- Star inputs: mass and current age; optional wind (mass loss rate, wind velocity) and a place in its galaxy (galactic radius, azimuth, height).
- Planet inputs: mass, density, albedo, rotation period, axial tilt, subsolar longitude, optional core fields.
- Moon inputs: mass, density, albedo.
- Orbit inputs: semi-major axis, eccentricity, inclination, longitude of periapsis, ascending node.
- The asteroid belt runs from the innermost gas giant's 4:1 to its 2:1 resonance; the Kuiper belt from the outermost one's 2:3 to its 1:2.
- A new project's default bodies are the Milky Way, Sol, Earth and the Moon, renamed to the names given.

### Where the facts come from
- `desktop/src/app/sigma/model.ts`, `sigma/groups.ts`, `shell/top-edge.ts`.
- `docs/guides/general-guide.md`, *2. Σ: the objects*; `docs/user-interface/solar-system.md`.
- `core/CLAUDE.md`, *Domain model hierarchy*, *Astronomy ports from the spreadsheet*, *Asteroid belts, asteroids, comets*.
