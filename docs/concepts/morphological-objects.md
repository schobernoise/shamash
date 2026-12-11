---
tags:
  - parameter-view
title: Morphological Objects
cover:
draft: true
updated: 2026-12-07T01:13:13
---

Morphological Objects are like traits that get added to other entities. For example, a planet can have an atmosphere and a magnetosphere. 

## Facts

### What it is
- Four types: **Magnetosphere**, **Atmosphere**, **Tectonics**, **Biosphere**.
- Each is its own entity in `world.yml`, linked to its body by `parent_moon_or_planet`; core calls them companions.
- A body has at most one of each.
- In Σ the body itself, with its orbit, is shown as a first entry named **Foundation**.

### Where it appears in the app
- Hovering a body in the top bar unfolds its objects as coloured dots.
- Σ's rail lists the body's objects ("Morphological objects"); **+** adds the types that are missing and allowed.
- Each has a drawing and a panel of input and output cards; **Remove** deletes it.

### The four objects
- **Atmosphere**: composition (`atm_composition`, percentages, nitrogen the balance) and surface pressure; gives sky colour, scale height, greenhouse effect. Its drawing's ring is editable per gas.
- **Magnetosphere**: the field's external structure (magnetopause, bow shock, magnetotail, auroral ovals); the dynamo lives on the planet's core fields. Needs the star's wind fields.
- **Tectonics**: mantle viscosity, radiogenic abundance, yield stress, continental fraction; gives the regime, plate speed, heat flux. φ's Tectonics layer generates plates from it.
- **Biosphere**: photosynthesis type; gives the plausible plant colour. With it the planet gets the **Plant color** lens.

### Limits
- Tectonics needs the planet's core fields and a star; a Moon is refused.
- Magnetosphere needs a star parent; a Moon parent fails.
- An Atmosphere on a Moon fails (a Moon has no surface temperature); nothing in the app attaches one.

### How it relates
- Hosts: [[concepts/stellar-objects|stellar objects]].
- Tectonics drives the maps: [[concepts/layers|layers]], [[calculations/tectonics|tectonics]].
- Their fields: [[development/definitions/properties/Atmosphere/atm_composition|Atmosphere]], [[development/definitions/properties/Magnetosphere/magnetopause_standoff|Magnetosphere]], [[development/definitions/properties/Tectonics/tectonic_regime|Tectonics]], [[development/definitions/properties/Biosphere/plant_color|Biosphere]] (see [[development/definitions/properties/index|Properties]]).

### Where the facts come from
- `desktop/src/app/sigma/model.ts` (`MORPH_TYPES`, `morphsOf`, `addableTypes`), `sigma/sigma-page.ts`, `sigma/groups.ts`.
- `core/CLAUDE.md`, *Domain model hierarchy* (`athmosphere.py`, `biosphere.py`, `magnetosphere.py`, `tectonics.py`).
- `docs/development/definitions/properties/*/parent_moon_or_planet.md`; `docs/guides/general-guide.md`, *2. Σ: the objects*.
