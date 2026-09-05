# Planet.gravity (computed)

Gravitational acceleration at `height_observer` above the ground:

$$
g = \frac{GM}{(R + h)^{2}}
$$

not at the surface itself, which is `surface_gravity` instead. Used
together with `radius` to give `horizon_distance` a physically consistent
vantage point.
