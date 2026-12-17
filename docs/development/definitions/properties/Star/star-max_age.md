---
tags:
title: Star.max_age (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
How long the star stays on the
[main sequence](https://en.wikipedia.org/wiki/Main_sequence), computed
from `mass` alone:

$$
t_{\mathrm{MS}} \approx 10^{10}\\,\mathrm{yr} \cdot
\begin{cases}
  (M/M_\odot)^{-2.5} & M/M_\odot > 0.43 \\\\
  (M/M_\odot)^{-1.0} & M/M_\odot \le 0.43
\end{cases}
$$

The $-2.5$ exponent falls straight out of combining two other relations
already in this model: a star's fuel supply scales with its mass ($\propto M$)
while it burns that fuel at a rate set by `luminosity` ($\propto M^{3.5}$),
so lifetime scales as $M/L \propto M^{-2.5}$ — the same scaling
[Wikipedia's main-sequence article](https://en.wikipedia.org/wiki/Main_sequence)
gives. The shallower $-1.0$ branch below 0.43 M☉ is a separate empirical
correction for the lowest-mass stars, where the $M^{3.5}$
mass–luminosity fit itself gets less accurate. `current_age` must stay
below this value — an age past it means the star has already left the
main sequence, which isn't represented in this model.
