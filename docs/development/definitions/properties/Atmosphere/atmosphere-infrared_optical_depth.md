---
tags:
title: Atmosphere.infrared_optical_depth (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
How opaque the air column is to the infrared the ground radiates, in the
simplest model there is: a **grey** atmosphere, one optical depth for all
infrared wavelengths. Each gas counts by its column mass, the mass above a
square metre,

$$
m_i = \frac{p_i\,M_i}{g\,M}
$$

with $p_i$ its partial pressure (its share of `atm_composition` times
`atmospheric_pressure`), $M_i$ its molar mass, $M$ `atm_molar_mass` and $g$
the parent body's `surface_gravity`.

| gas | optical depth | from |
| --- | --- | --- |
| water vapour | $C\,k\,m$, $k$ = 0.01 m²/kg, $C$ = 3.8973 | Pujol & North 2003, eq. 7 ([doi:10.3402/tellusa.v55i4.12101](https://doi.org/10.3402/tellusa.v55i4.12101)); $C$ is fitted and stands for clouds too |
| CO₂ | $a \ln(1 + m/m_0) + b\,m\,p_s$ | the logarithm of Myhre et al. 1998 ([doi:10.1029/98GL01908](https://doi.org/10.1029/98GL01908)), plus pressure broadening |
| methane | $d\,\sqrt{m}$ | the square root of Myhre et al. 1998 and Etminan et al. 2016 ([doi:10.1002/2016GL071930](https://doi.org/10.1002/2016GL071930)) |

$p_s$ is `atmospheric_pressure`. The constants are fitted in
naturedynamics (`CO2_GREY_DEPTH`, `CH4_GREY_DEPTH`) to four targets: CO₂
carries about 20 % of Earth's greenhouse effect (Schmidt et al. 2010,
[doi:10.1029/2010JD014287](https://doi.org/10.1029/2010JD014287)), doubling
it warms Earth 3 K (the IPCC AR6 best estimate), Venus's 92 bar of CO₂ give
737 K, and methane from 1750 to 3500 ppb warms Earth 0.52 K (Etminan et al.
2016's 0.64 W/m² at 3 K per 3.7 W/m²). $C$ keeps the seed Earth at its
temperature.

Earth's column: 1.002 from water vapour, 0.250 from CO₂, 1.252 together.
Nitrogen, oxygen, argon and every other gas are left out.

The planet's `greenhouse_effect` is computed from this.

## Limits

Grey is crude: the real infrared spectrum has a window between 8 and 12 µm
where water vapour hardly absorbs. Water vapour is the share you give, not
what the temperature would evaporate, so there is no water vapour feedback;
the 3 K per doubling stands in for it. The broadening term is fitted to
Venus alone, and nothing between 1 and 92 bar of CO₂ checks it.
