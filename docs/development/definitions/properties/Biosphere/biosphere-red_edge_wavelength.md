---
tags:
title: Biosphere.red_edge_wavelength (computed)
cover:
draft: false
updated: 2026-12-11T19:36:42
---
The wavelength where leaf reflectance jumps sharply past the pigment
absorption bands — vegetation strongly absorbs visible light for
photosynthesis but reflects near-infrared light it can't use, producing a
sharp step known on Earth as the
[vegetation red edge](https://en.wikipedia.org/wiki/Red_edge):

$$
\lambda_{\text{edge}} = \lambda_{Qy} + 2 \cdot w
$$

where $\lambda_{Qy}$ is `pigment_absorption_peak` and $w$ is the pigment
band's half-width (broadened when photons are scarce — see
`photon_availability`). This structural feature, more than the colour
itself, is what real biosignature searches look for, since it survives
even when exact pigment colour is uncertain.
