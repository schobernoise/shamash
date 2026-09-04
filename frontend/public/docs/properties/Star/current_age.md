# Star.current_age

How far along the star's main-sequence lifetime it is, in billions of
years. Must stay below `max_age` (the star's computed main-sequence
lifetime) — an age past that point means the star has already left the
main sequence, which this model doesn't represent.

## How it's used here

`max_age` comes from `naturedynamics.astrophysics.stellar
.main_sequence_lifetime(mass)`. `current_age` also feeds `luminosity` (via
`stellar_luminosity_by_age`) and the `star_supports_earthlike_life` check,
which requires at least 3.5 billion years for life to plausibly have
evolved.
