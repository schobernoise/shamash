# Planet.max_total_tidal_forces (computed)

Peak tidal acceleration gradient from the star plus every moon in
`moons`, combined. From the spreadsheet's own scale: **<1** = milder
tides than Earth's, **~1** = about the same, **>1** = more extreme.

Starts from `main_star_tidal_forces`'s max (perihelion) value, then adds
each moon's `main_planet_tidal_forces` max on top — this is the one
calculation that actually reads the `moons` list.
