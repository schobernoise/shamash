---
tags:
title: Star.star_color (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
A blackbody-to-sRGB approximation of the star's colour, from
`temperature`. Exports as `[[r,g,b], "#hex"]` — the swatch shown on the
Star panel and in the Overview's Starlight card. Sol: `#FFF1EA`, a
believable warm white rather than the cartoon "yellow sun" — real
sunlight is close to white, and the yellow appearance from the ground is
mostly atmospheric scattering (see `Atmosphere.sky_color`), not the
star's intrinsic colour.

## How it's computed

Three steps. First, [Planck's law](https://en.wikipedia.org/wiki/Planck%27s_law)
gives the star's blackbody spectral radiance at every visible wavelength:

$$
B_\lambda(\lambda, T) = \frac{2hc^{2}}{\lambda^{5}} \cdot
\frac{1}{e^{hc/(\lambda k_B T)} - 1}
$$

Second, that spectrum is integrated against the
[CIE 1931](https://en.wikipedia.org/wiki/CIE_1931_color_space) colour
matching functions to get CIE XYZ tristimulus values, then normalised to
chromaticity — the absolute brightness is deliberately thrown away here,
since this property reports a *hue*, not how bright the star looks (that's
`apparent_brightness`'s job). Third, XYZ converts to linear sRGB via a
fixed D65 matrix, with out-of-gamut colours desaturated toward white
(rather than clipped, which would shift the hue) and the result gamma
-encoded. The same three-step pipeline, run in reverse for a *reflected*
colour instead of an emitted one, is what `Atmosphere.sky_color`,
`Biosphere.plant_color` and `Moon`'s colour properties all build on.
