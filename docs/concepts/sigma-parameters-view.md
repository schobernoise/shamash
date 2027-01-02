---
tags:
  - parameter-view
title: Parametrical View
cover:
draft: false
updated: 2027-01-02T14:00:00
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
- The Life lens of a planet with a Biosphere says which limits the planet keeps for single cells, complex cells (cells with a nucleus), animals and humans:

  | | temperature | oxygen | carbon dioxide |
  |---|---|---|---|
  | single cells | −20 to 122 °C | | |
  | complex cells | −20 to 60 °C | | |
  | animals | 0 to 47 °C | at least 0.008 atm | at most 0.03 atm |
  | humans | −11 to 26 °C | 0.16 to 0.5 atm | at most 0.005 atm |

  Temperature gives the share of the surface, from the Climate lens's temperatures by latitude: the warmest month has to reach the lower limit and the yearly mean has to stay below the upper one. For humans the yearly mean has to lie between both. On Earth that is 87 % for animals and 73 % for humans. Water means that the planet has an atmosphere and its oceans don't boil away; an ocean that is frozen all year still counts as water. A dash means that no limit is set.
- The limits in the Life lens are rough. The 122 °C were measured under the pressure of the deep sea. The temperatures for humans are the yearly means of the places where mammals live; people also live in hotter places. The 0.008 atm oxygen is enough for a sponge, large animals need more. The 0.03 atm carbon dioxide is where the most sensitive fish begin to die, and 0.005 atm is a limit for workplaces, which people survive above.
- A planet's Tides lens draws the height of the water at one place on its equator over a month of the chosen moon: the sum of the tides its moons and its star raise, with a line for each of them. It covers several months when a day lasts longer than one, and a single day when the planet has no moon. ▲ is a high water, ▽ a low one, the dark bands are the nights. **Spring tide** is the largest difference between a high water and the low water before or after it, **Neap tide** the smallest. When tides follow each other quickly the chart shows only a stretch of 200 that contains the moment; spring and neap tide are then taken from the whole month, or from the first 4000 tides of it. A moon's Tides lens has the same chart for that moon, under its drawing.
- A planet's Calendar lens draws one year: its months, the solstices and equinoxes, every new moon ◆ and full moon ◇ of the chosen moon, and a dashed ring around a moon with an eclipse. The rings are left out above about 180 new moons a year and the moons above 400; **Sky this year** still counts them. **Calendar type** is **Solar** (the year follows the seasons), **Lunar** (each month begins with a new moon, the year drifts through the seasons) or **Lunisolar** (each month begins with a new moon, a leap month keeps the year in the seasons). Lunar and Lunisolar need a moon whose month is at least a day and at most a year. When the chosen moon or day rules these out, the lens shows Solar. The **Leap rule** is the closest one that repeats within 40 years. Over centuries its error adds up, and the year start slowly leaves the season. A Lunar calendar follows the moon itself, so there the rule only describes the pattern of its longer years.
- Both lenses count from the star's **Epoch**: then it is midnight and the spring equinox, and every moon is new. Year 1 is the first year that begins then or later. The calendar opens in the year of the moment, or in year 1 when the moment lies before year 1 or after year 9999. What is chosen in these lenses is not saved.
- In both lenses new and full moons come at even intervals and a moon is always equally far away. On eccentric orbits they really come earlier or later, for Earth and its Moon by up to about 14 hours, and the tides are higher while the moon is near.
- A planet that always shows its star the same face has no calendar, nor has one whose day lasts as long as its year or longer.
- The padlock beside a planet's `radius` or `surface_gravity`, or a moon's `radius`, keeps that value while `mass` or `density` changes: the other of the two follows. A slider or pin stops where the other reaches the end of its range; a typed number may go beyond it.
- An Atmosphere's gases are a list with a slider on a logarithmic scale from 0.0001 to 100 % and a number each; nitrogen is the rest.
- `habitability_factors` are bars from 0 to 1, in the warning colour below 1.
