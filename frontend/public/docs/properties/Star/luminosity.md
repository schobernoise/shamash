# Star.luminosity (computed)

How much light the star emits, in watts (Sol = 1 L☉ = 3.846×10²⁶ W).

**Computed, not an input.** Derived from `mass` and `current_age` via
`naturedynamics.astrophysics.stellar.stellar_luminosity_by_age`, which is
meant to brighten a star as it ages toward the end of its main-sequence
life (up to ~30% brighter). In practice that term is currently
suppressed by a unit mismatch inside the underlying library (age is passed
in seconds to a function documented in years), so `luminosity` today
reduces to the simpler `L☉·(M/M☉)^3.5` relation — which is exactly why Sol
reads almost exactly 1.000 L☉. Fixing the age term properly would need to
also address that `M^3.5` is already calibrated to the Sun's *present*
luminosity, or the brightening double-counts; that's a modelling decision
rather than a straightforward bugfix.

## How it's used here

`luminosity` feeds `temperature` (via the Stefan-Boltzmann relation with
`radius`), `magnitude`, and `habitable_zone`.
