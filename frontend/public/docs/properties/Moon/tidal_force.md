# Moon.tidal_force (computed)

Tidal acceleration gradient this moon experiences **from the parent
planet**, evaluated at the orbit's `semi_major_axis` as a representative
distance — the actual distance varies between perihelion and aphelion,
but there's no current-time/epoch model to pick an exact point in the
orbit (the same limitation `Orbit.true_anomaly` has).

Essentially the same quantity as `main_planet_tidal_forces`, just
evaluated at one representative distance instead of the (min, max) pair.

