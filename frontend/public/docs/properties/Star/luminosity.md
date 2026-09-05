# Star.luminosity (computed)

How much light the star emits, in watts (Sol = 1 L☉ = 3.846×10²⁶ W).

**Computed, not an input.** Derived from `mass` and `current_age` via
`naturedynamics.astrophysics.stellar.stellar_luminosity_by_age`:

$$
L = L_\odot \left(\frac{M}{M_\odot}\right)^{3.5}
    \left(1 + 0.3 \cdot \min\\!\left(\frac{t}{t_{\mathrm{MS}}}, 1\right)\right)
$$

where $t_{\mathrm{MS}}$ is `max_age`. The base term,
$L \propto M^{3.5}$, is the classic
[mass–luminosity relation](https://en.wikipedia.org/wiki/Mass%E2%80%93luminosity_relation),
first shown by Arthur Eddington in the 1920s to follow from the internal
physics of a star (radiative transfer through a self-gravitating gas
sphere) rather than being an empirical curve-fit; 3.5 is the commonly-used
exponent for main-sequence stars in this mass range. The bracketed term is
meant to brighten a star as it ages toward the end of its main-sequence
life (up to ~30% brighter). In practice that term is currently
suppressed by a unit mismatch inside the underlying library (age is passed
in seconds to a function documented in years), so `luminosity` today
reduces to the bare $L_\odot(M/M_\odot)^{3.5}$ term — which is exactly why
Sol reads almost exactly 1.000 L☉. Fixing the age term properly would need
to also address that $M^{3.5}$ is already calibrated to the Sun's
*present* luminosity, or the brightening double-counts; that's a modelling
decision rather than a straightforward bugfix.

## How it's used here

`luminosity` feeds `temperature` (via the Stefan-Boltzmann relation with
`radius`), `magnitude`, and `habitable_zone`.
