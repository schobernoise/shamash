---
tags:
  - parameter-view
title: Parameters View
cover:
draft: true
updated: 2026-12-11T20:00:00
---
## Facts

### What it is
- Σ is the view where the world's values are set: stars, planets, moons, asteroid belts and the objects attached to them.
- Every change is saved to `world.yml` in the project folder a second later, or at once with ctrl+s or **Save** in the logo menu.
- Computed values update as you type.

### Where it appears in the app
- The Σ button of the mode switch in the top bar ("Parameters (Σ)").
- A body is picked in the top bar's bodies; hovering it unfolds its morphological objects (magnetosphere, atmosphere, tectonics, biosphere).
- The column on the left (the rail) switches between the body's **Objects** and its **Lenses**; **+** adds the objects that are missing.
- Each object has a drawing and a panel: the cards on the left are inputs, the cards on the right what follows from them.
- Values are edited by slider, by a handle in the drawing, by stepping with ‹ ›, or by typing.
- The panel's header edits the name and description; **Remove** deletes the object, and after confirmation everything that hangs off it.
- The **+** at the end of the bodies adds a planet, a moon, or an asteroid belt once the star has a gas giant (a planet of at least 10 Earth masses).
- The system lenses sit at the top right of the top bar: Stellar neighborhood, Galaxy, Solar system, Matrix.
- Hovering a field, a value or an ⓘ shows what it is, its unit and its range; property names link to their docs pages.
- **Map Import** in the top bar shows in Σ only, and only with a project open.
- **History** lists this session's parameter changes; ctrl+z and ctrl+shift+z undo and redo them. Maps are not part of it.

### How it relates
- Objects: [[concepts/stellar-objects|stellar objects]] and their [[concepts/morphological-objects|morphological objects]].
- Lenses: [[concepts/lenses|object lenses]] per body, [[concepts/system-lenses|system lenses]] for the whole system.
- The other view: [[concepts/phi-mapping-view|φ, the mapping view]]; see [[concepts/views|views]].
- Every field and property has a page under [[development/definitions/properties/index|Properties]].

### Details
- The input and output cards are grouped per type, e.g. a Planet's inputs: Body, Surface, Rotation, Core, Relations; its outputs: Body, Core and field, Under the star, Tides, Habitability.
- A body's first entry in the rail is **Foundation**: the body itself and its orbit.
- Drawings exist for Foundation, Atmosphere, Magnetosphere, Tectonics, Biosphere and the asteroid belt; each has a save button (PNG, JPG, SVG) at its top right.
- The asteroid belt page draws the belt between the gas giant's 4:1 and 2:1 resonances, lists its asteroids and the star's comets, and marks an asteroid outside the belt's edges.

### Where the facts come from
- `docs/guides/general-guide.md`, sections *Guide*, *2. Σ: the objects*, *Indicators*.
- `desktop/src/app/sigma/sigma-page.ts`, `sigma/groups.ts`, `sigma/model.ts`, `sigma/figures/`, `shell/top-edge.ts`.
- `docs/user-interface/export.md`, *Graphics*.
