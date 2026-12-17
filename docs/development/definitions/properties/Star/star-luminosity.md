---
tags:
title: Star.luminosity (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
How much light the star emits, in watts (Sol = 1 L☉ = 3.846×10²⁶ W).

**Computed, not an input.** Derived from `mass` and `current_age` via
`naturedynamics.astrophysics.stellar.stellar_luminosity_by_age`:

$$
L = L_\odot \left(\frac{M}{M_\odot}\right)^{3.5}
    \frac{1 + 0.3 f}{1 + 0.3 f_\odot}, \qquad
f = \min\\!\left(\frac{t}{t_{\mathrm{MS}}}, 1\right), \quad f_\odot = 0.46
$$

where $t_{\mathrm{MS}}$ is `max_age`. The base term,
$L \propto M^{3.5}$, is the classic
[mass–luminosity relation](https://en.wikipedia.org/wiki/Mass%E2%80%93luminosity_relation),
first shown by Arthur Eddington in the 1920s to follow from the internal
physics of a star (radiative transfer through a self-gravitating gas
sphere) rather than being an empirical curve-fit; 3.5 is the commonly-used
exponent for main-sequence stars in this mass range. The fraction brightens
a star as it ages along the main sequence, by 30% from birth to its end.
Because $M^{3.5}$ is calibrated to the Sun as it is today, the term is
divided by the Sun's own ($f_\odot$: 4.6 of its 10 Gyr), so Sol reads
exactly 1.000 L☉ at 4.6 Gyr. A solar-mass star is 0.879 L☉ at birth and
1.142 L☉ at the end of its main sequence; past `max_age` it stays there.

## How it's used here

`luminosity` feeds `temperature` (via the Stefan-Boltzmann relation with
`radius`), `magnitude`, and `habitable_zone`.
