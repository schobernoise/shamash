---
tags:
title: Star.star_class (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
[Spectral classification](https://en.wikipedia.org/wiki/Stellar_classification)
(letter + subclass number, e.g. `G2.9`) from `temperature` alone, by
matching against known class temperature ranges (O, B, A, F, G, K, M, L —
most to least massive/luminous, each split 0-9, where 0 is hottest within
the class). Sol = G2.9.

Within whichever class's $[T_{\text{low}}, T_{\text{high}}]$ range
`temperature` falls into, the subclass number is a linear interpolation:

$$
\text{subclass} = 10 \cdot \frac{T_{\text{high}} - T}{T_{\text{high}} - T_{\text{low}}}
$$

so `0` sits at the hot edge of the class and `9.9` at the cool edge — Sol
at 5770.76 K falls just inside G (5200–6000 K), giving G2.9.

Class L covers 1300–2400 K, the stars below about 0.08 M☉ here.

Raises `ValueError` if `temperature` falls outside every supported range
— this is what silently broke the whole export when `Star.radius`'s unit
bug made temperature come out at 0.35 K; fixing the underlying bug is
what made this reliably classify again.

The trailing `V` real stars carry (e.g. `G2V`) — meaning "main
sequence" — isn't tracked here; this model assumes every star is on the
main sequence.
