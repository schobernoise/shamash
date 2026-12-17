---
tags:
title: Star.star_supports_earthlike_life (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Whether this star could host an Earth-like biosphere at all, as a coarse
yes/no gate:

$$
0.5 \le \frac{M}{M_\odot} \le 1.4 \quad\text{and}\quad t_{\text{age}} \ge 3.5\\,\mathrm{Gyr}
$$

(roughly how long Earth's own biosphere took to develop complex life).
The mass band excludes stars whose
[main-sequence lifetime](https://en.wikipedia.org/wiki/Main_sequence)
(see `max_age`) is too short for multicellular life to plausibly evolve
at the high end, and stars cool/red enough to raise other complications
(tidal locking in their much closer-in habitable zone, more frequent
flare activity) at the low end — this model doesn't check either of
those directly, so the mass band is a coarse proxy for both.

This is a **star-level** gate only — it doesn't check `habitable_zone`
against any particular planet's orbit. For the fuller, per-planet
picture (which does account for orbital distance, albedo, greenhouse
effect, and more), see `Planet.habitability` instead.
