---
tags:
title: Star.habitable_zone (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The (inner, outer) distance range, in AU, where a planet like Earth can keep
liquid water. Inside it, a runaway greenhouse boils the oceans away; outside
it, even the strongest greenhouse a CO₂ atmosphere can have is too weak. The
planet's own `albedo_bond` and `greenhouse_effect` are not part of it.

1 AU (astronomical unit) = the Earth-Sun distance = ~150,000,000 km.

## How it's computed

The conservative limits of
[Kopparapu et al. 2014](https://arxiv.org/abs/1404.5292) for a planet of one
Earth mass: runaway greenhouse and maximum greenhouse. Each limit is a stellar
flux, as a polynomial in the star's `temperature` ($T_\star = T - 5780$ K,
$T$ kept within their 2600–7200 K):

$$
S = S_\odot + a T_\star + b T_\star^2 + c T_\star^3 + d T_\star^4, \qquad
d_{\mathrm{edge}} = \sqrt{\frac{L/L_\odot}{S}}\ \mathrm{AU}
$$

| Limit | $S_\odot$ | $a$ | $b$ | $c$ | $d$ |
| --- | --- | --- | --- | --- | --- |
| Runaway greenhouse (inner) | 1.107 | 1.332e-4 | 1.58e-8 | −8.308e-12 | −1.931e-15 |
| Maximum greenhouse (outer) | 0.356 | 6.171e-5 | 1.698e-9 | −3.198e-12 | −5.575e-16 |

The temperature matters because a red star's light is mostly infrared, which a
planet's air absorbs better: a planet of a red dwarf needs less light to be as
warm.

Sol reads 0.951–1.677 AU, so Mars at 1.52 AU lies inside. A star of
0.0898 M☉ at 7.6 Gyr reads 0.026–0.053 AU.
