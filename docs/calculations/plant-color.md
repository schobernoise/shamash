---
tags:
title: Plant Color
cover:
draft: true
updated: 2026-12-11T20:00:00
---
## Facts

### What it is
- A plausible colour of a world's plant life, computed by the `Biosphere` companion entity from its star's light and the body's atmosphere.
- The same colour pipeline as `Star.star_color` and `Atmosphere.sky_color`.
- A plausibility envelope, not a prediction: every stage is deliberately coarser than research-grade.
- The map's [[calculations/texture|texture]] does not read it; the texture uses its own fixed palette.

### Inputs
- The body's star: its temperature, and its apparent brightness at the body's perihelion and aphelion.
- The body's `Atmosphere`, if it has one: its Rayleigh optical depths per wavelength. An airless body gets unfiltered starlight.
- `photosynthesis_type`: `oxygenic` (default) or `anoxygenic`.

### How it works (shamash-core `Biosphere`, naturedynamics `photosynthesis` and `photometry`; pipeline after Kiang et al. 2007)
1. Starlight at the top of the atmosphere: a blackbody spectrum at the star's temperature, 380–780 nm in 1 nm steps, at the mean of the perihelion and aphelion brightness (plants integrate over a season).
2. Surface irradiance: each wavelength times the Beer–Lambert transmission of the Rayleigh optical depth, at air mass 1.
3. Photon flux per wavelength from the irradiance; pigment decisions are made on photon flux, since photosynthesis is quantum-driven.
4. Pigment peak (Qy band): the wavelength with the most photons, capped at the pathway's red limit: 700 nm oxygenic, 1100 nm anoxygenic (in practice 780 nm, the end of the wavelength grid).
5. Photon availability: the photon flux summed up to the red limit, relative to Earth's full sun.
6. Band width: 55 nm, broadened by scarcity^0.9 where scarcity = 1 / availability, clipped to 1–3, so dim stars darken foliage.
7. Leaf reflectance: two Gaussian absorption bands, Qy at the peak (depth 0.92) and the Soret band fixed at 430 nm (depth 0.78, 0.7 of the width), floored at 0.04 cuticle reflection, rising to 0.45 past the red edge.
8. Red edge: the Qy peak + 2 × the band width.
9. Colour: the reflectance under the surface light through the CIE 1931 colour matching functions to XYZ and sRGB (D65), von Kries adapted: each channel divided by a perfect white diffuser under the same light, so a white object reads white under any star and the hue is the leaf's own.

### Output
- `plant_color` (`[[r, g, b], "#hex"]`), `photon_flux_peak`, `pigment_absorption_peak`, `photon_availability`, `red_edge_wavelength`.

### Numbers
- Earth: `#B3F49A` (green), photon availability within 5 % of the measured ~2000 µmol/m²/s; this calibration is the test the pipeline is held to.
- Sweeping the star's temperature walks the colour red → teal → green (near the Sun, 5771 K) → yellow-green → olive → near-black around the coolest stars.
- At 2885 K: oxygenic `#523F36` (near-black), anoxygenic `#D6B077`; for a Sun-like star both pathways give the same colour.

### Limits
- Blackbody starlight rather than a real stellar spectrum, Rayleigh-only atmospheric filtering, a two-band pigment model rather than a full leaf optical model.
- Hot F-type stars do not give the yellow or orange some sources expect.
- Near-infrared pigments are only partly representable: the grid ends at 780 nm, while the real anoxygenic limit is near 1100 nm.
- A Moon cannot hold a Biosphere today: the parent must provide `parent_star`, which a Moon does not (`legal_parent_types` gives Planet, plus AsteroidBelt and Comet, which match by capability only). The Biosphere property page still says "Planet or Moon".
- The red edge, more than the colour, is what real biosignature searches look for.

### Where the facts come from
- `core/src/shamash/models/planetary/biosphere.py`; `core/CLAUDE.md` (notes on `Biosphere.surface_irradiance`).
- naturedynamics: `biophysics/photosynthesis.py`, `astrophysics/photometry.py`, `constants.py`.
- The property pages under `docs/development/definitions/properties/Biosphere/`.

Properties and sources: [[development/definitions/properties/Biosphere/plant_color|plant_color]], [[development/definitions/properties/Biosphere/photon_availability|photon_availability]], [[development/definitions/properties/Biosphere/pigment_absorption_peak|pigment_absorption_peak]], [[development/definitions/properties/Biosphere/red_edge_wavelength|red_edge_wavelength]].
