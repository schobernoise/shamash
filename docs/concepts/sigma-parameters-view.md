---
tags:
  - parameter-view
title: Parametrical View
cover:
draft: false
updated: 2027-01-02T00:30:00
ai-written: true
---

Σ is the view where the world's values are set: stars, planets, moons, asteroid belts and the objects attached to them. Every change is saved to `world.yml` in the project folder a second later, or at once with ctrl+s or **Save** in the logo menu. Computed values update as you type.


- Objects: [[stellar-objects|stellar objects]] and their [[morphological-objects|morphological objects]].
- Lenses: [[lenses|object lenses]] per body, [[galaxy-lens|system lenses]] for the whole system.
- The other view: [[phi-mapping-view|φ, the mapping view]]; see [[view-switcher|views]].
- Every field and property has a page under [[development/definitions/properties/index|Properties]].

### Details
- The input and output cards are grouped per type, e.g. a Planet's inputs: Body, Surface, Rotation, Core, Relations; its outputs: Body, Core and field, Under the star, Tides, Habitability.
- A body's first entry in the rail is **Foundation**: the body itself and its orbit.
- Drawings exist for Foundation, Atmosphere, Magnetosphere, Tectonics, Biosphere and the asteroid belt; each has a save button (PNG, JPG, SVG) at its top right.
- In a planet's Foundation drawing two pins set its core: the right one `core_mass_fraction`, the left one `core_liquid_fraction`. The dark part of the core is solid, the lighter part liquid. Without all three core values no core is drawn.
- A moon's Foundation has a bar with its distance from the planet, on a logarithmic scale that starts where the two bodies touch. The pin above the bar sets `semi_major_axis`, the pin below the farthest point, and with it `eccentricity`. The bar marks the Roche limit, half the Hill radius, beyond which the star pulls the moon away, and the synchronous distance, where a month lasts as long as the planet's rotation.
- The asteroid belt page draws the belt between the gas giant's 4:1 and 2:1 resonances, lists its asteroids and the star's comets, and marks an asteroid outside the belt's edges.
- In a planet's Climate lens, pins set the axial tilt, the land share (`continental_fraction`, only with Tectonics) and the rotation period. The pin on the chart sets the mean temperature: shamash then moves the value chosen under **Target**, the semi-major axis, the albedo or the star's mass. A mean that cannot be reached puts the pin back at the nearest one.
- A planet that always shows its star the same face (`days_per_year` below 0.01) has no tilt pin in the Climate lens: top to bottom is the distance from the point under the star, 0° to 180°. The rotation pin catches at the length of the year. A change of the orbit's size or the star's mass then changes `rotation_period` too, so the planet stays that way; a `rotation_period` that differs from the year by 1 % or more ends it.
- The padlock beside a planet's `radius` or `surface_gravity`, or a moon's `radius`, keeps that value while `mass` or `density` changes: the other of the two follows. A slider or pin stops where the other reaches the end of its range; a typed number may go beyond it.
- An Atmosphere's gases are a list with a slider on a logarithmic scale from 0.0001 to 100 % and a number each; nitrogen is the rest.
- `habitability_factors` are bars from 0 to 1, in the warning colour below 1.
