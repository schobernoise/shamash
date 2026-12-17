---
tags:
title: Biosphere.plant_color (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Plausible `[[r,g,b], "#hex"]` colour of this world's plant life, run
through the same colour pipeline as `Star.star_color` and
`Atmosphere.sky_color`:
[surface irradiance](https://en.wikipedia.org/wiki/Irradiance) →
photon flux → pigment absorption peak → leaf reflectance → CIE XYZ →
sRGB, in the style of Kiang et al.'s work on alien-star photosynthesis.
[Von Kries adapted](https://en.wikipedia.org/wiki/Von_Kries_coefficient_law)
to the local star: a white object still reads white regardless of the
sun's own colour, so what comes out is the *leaf's own hue*, not the
starlight's cast.

**Earth's calibration is the test that matters**: this must land on
`#B3F49A` (green), and `photon_availability` near 1.0. Sweeping stellar
temperature walks the colour red → teal → green (near Sol, 5771 K) →
yellow-green → olive → near-black around the coolest stars (2885 K) —
matching the qualitative gradient described in the research literature
for cool-star biospheres. Hot/F-type stars do *not* reproduce the
"yellow or orange" some sources expect; that's this model being honest
about its own physics, not a bug to tune away.

Every stage feeding this is deliberately coarser than research-grade:
blackbody starlight rather than a real stellar spectrum, Rayleigh-only
atmospheric filtering, a two-band pigment model rather than a full leaf
optical model. What comes out is a plausibility envelope, not a
prediction.
