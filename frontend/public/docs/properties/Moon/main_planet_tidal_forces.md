# Moon.main_planet_tidal_forces (computed)

Tidal acceleration gradient this moon experiences from the parent planet,
at **(min, max)** — min at the orbit's aphelion, max at perihelion.
Essentially the same quantity as `tidal_force`, evaluated at the actual
distance range instead of one representative point. Its max value is what
`Planet.max_total_tidal_forces` sums across every moon of that planet.
