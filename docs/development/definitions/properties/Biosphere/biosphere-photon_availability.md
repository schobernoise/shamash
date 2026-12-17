---
tags:
title: Biosphere.photon_availability (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Harvestable [photosynthetically active](https://en.wikipedia.org/wiki/Photosynthetically_active_radiation)
photon supply relative to Earth's full sun (1.0 = Earth):

$$
\text{availability} = \frac{\sum_{\lambda \le \lambda_{\text{red limit}}} \Phi(\lambda)}{\Phi_{\text{Earth}}}
$$

where $\Phi(\lambda)$ is the surface photon flux density and
$\Phi_{\text{Earth}}$ the real measured Earth reference
(~2000 µmol/m²/s). Below 1.0, the pigment absorption band broadens —
scarce photons force absorption across more of the spectrum, which is
what darkens foliage around cool, dim stars.

This is the property the whole pipeline is calibrated against: Earth's
value lands within 5% of the real measured photosynthetic photon flux
density (~2000 µmol/m²/s). If a change breaks that, the change is wrong,
not the reference.
