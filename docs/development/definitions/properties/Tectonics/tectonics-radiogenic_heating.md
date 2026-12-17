---
tags:
title: Tectonics.radiogenic_heating (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The heat the mantle's radioactive isotopes make per kg, at the body's age
(its star's `current_age`). U-238, U-235, Th-232 and K-40 each decay
exponentially; going back from Earth's present concentrations,

$$
H = a \sum_i h_i \, C_i \, e^{\lambda_i (4.5\,\text{Gyr} - t)}
$$

with $a$ the `radiogenic_abundance`, $h_i$ each isotope's heat per kg,
$C_i$ its present concentration and $\lambda_i = \ln 2 / t_{1/2}$
(Turcotte & Schubert, *Geodynamics*, table 4.2). Earth today: 5.0e-12 W/kg,
about 20 TW for the whole mantle; at formation almost five times as much.
