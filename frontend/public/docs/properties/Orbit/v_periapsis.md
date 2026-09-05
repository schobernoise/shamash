# Orbit.v_periapsis (computed)

Orbital speed at periapsis (closest approach) — the fastest point of the
orbit, via the [vis-viva equation](https://en.wikipedia.org/wiki/Vis-viva_equation):

$$
v = \sqrt{GM\left(\frac{2}{r} - \frac{1}{a}\right)}
$$

evaluated at $r = $ `perihelion_distance`. Higher eccentricity makes this
faster relative to `v_apoapsis`; a circular orbit (eccentricity 0) makes
the two equal.
