# Star.star_supports_earthlike_life (computed)

Whether this star could host an Earth-like biosphere at all, as a coarse
yes/no gate: `mass` between 0.5 and 1.4 M☉, and `current_age` at least
3.5 billion years (roughly how long Earth's own biosphere took to
develop complex life).

This is a **star-level** gate only — it doesn't check `habitable_zone`
against any particular planet's orbit. For the fuller, per-planet
picture (which does account for orbital distance, albedo, greenhouse
effect, and more), see `Planet.habitability` instead.
