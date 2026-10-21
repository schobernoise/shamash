# Atmosphere.temperature (computed)

At **(perihelion, aphelion)**: just the parent body's
`surface_temperature`, resolved here. Equilibrium temperature depends on
the parent's received flux, albedo and greenhouse effect — not on what
this atmosphere is made of — so the physics lives on `Planet
.surface_temperature` and this property only looks it up.

Raises `AttributeError` if the parent is a Moon, since a Moon has no
`surface_temperature` to resolve (no `greenhouse_effect` field). See
`parent_moon_or_planet`.
