---
tags:
title: Biosphere.pigment_absorption_peak (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Where the plant pigment's main absorption band (the Qy band) sits —
`photon_flux_peak`, capped at `photosynthesis_type`'s red limit. Around
cool stars, where the true photon peak sits past that limit, the pigment
settles at the reddest wavelength that can still usefully drive
photosynthesis.

A second, fixed band (the [Soret band](https://en.wikipedia.org/wiki/Soret_peak),
near 430 nm — porphyrin chemistry sets it) also exists in the underlying
model as a Gaussian centred there, alongside the Qy band's own Gaussian
centred at this peak:

$$
A(\lambda) = d_{Qy} \cdot e^{-\frac{1}{2}\left(\frac{\lambda - \lambda_{Qy}}{w}\right)^2}
           + d_{\text{Soret}} \cdot e^{-\frac{1}{2}\left(\frac{\lambda - 430}{0.7w}\right)^2}
$$

but only the Qy peak is exported separately; the Soret band's position is
fixed and not itself a modelled quantity.
