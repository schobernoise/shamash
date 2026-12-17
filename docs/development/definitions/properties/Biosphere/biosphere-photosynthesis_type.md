---
tags:
title: Biosphere.photosynthesis_type
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Either `"oxygenic"` (Earth's kind —
[splits water](https://en.wikipedia.org/wiki/Photosynthesis), capped near
700 nm) or `"anoxygenic"` (uses
[H₂S/Fe²⁺/H₂ instead](https://en.wikipedia.org/wiki/Anoxygenic_photosynthesis),
energetically cheaper, reaches further into the near-infrared). Sets the
red limit `pigment_absorption_peak` can settle at.

Only really matters around cool stars — for a Sun-like star both pathways
give the same answer, while at 2885 K oxygenic gives a near-black
`#523F36` and anoxygenic a warmer `#D6B077`. Note the anoxygenic cap is
still 780 nm here (the edge of the visible-light wavelength grid this
model works over) even though the real biological limit is closer to
1100 nm — near-infrared pigments are only partly representable in this
pipeline.

A plain `str`, not an Enum-typed field: the loader does no enum coercion,
so an Enum field would stop round-tripping through export correctly.
