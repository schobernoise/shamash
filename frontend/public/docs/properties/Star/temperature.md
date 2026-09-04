# Star.temperature (computed)

The star's effective surface temperature, in kelvin.

**Computed, not an input.** Derived from `luminosity` and `radius` via the
Stefan-Boltzmann relation (`effective_temperature`). Since both of those
are themselves derived from `mass` (and `current_age`), temperature is
ultimately a function of those two inputs alone.

## How it's used here

`temperature` decides `star_class` (spectral classification, by matching
against `naturedynamics.constants.CLASS_TEMP_RANGES`) and `star_color`
(a blackbody-to-sRGB conversion). Sol lands at 5771 K against a real
5772 K; accuracy degrades toward the ends of the main sequence, following
`radius`'s own accuracy there.
