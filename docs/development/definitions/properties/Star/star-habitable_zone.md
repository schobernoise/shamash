---
tags:
title: Star.habitable_zone (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The (inner, outer) distance range, in AU, where a planet receives
Earth-like levels of stellar heating. A planet orbiting within this band
receives roughly the same flux Earth receives from the Sun; outside it,
runaway greenhouse or a frozen surface become likely (subject to the
planet's own `albedo_bond`/`greenhouse_effect`, which this bound doesn't
account for).

1 AU (astronomical unit) = the Earth-Sun distance = ~150,000,000 km.

## How it's computed

Standard inverse-square-law bounds around the star's `luminosity`
(converted to solar luminosities first):

$$
d_{\mathrm{inner}} = \sqrt{\frac{L/L_\odot}{1.1}}\ \mathrm{AU}, \qquad
d_{\mathrm{outer}} = \sqrt{\frac{L/L_\odot}{0.53}}\ \mathrm{AU}
$$

The 1.1 and 0.53 coefficients are the "conservative" habitable-zone flux
limits (runaway greenhouse at the inner edge, maximum-greenhouse CO₂
condensation at the outer edge) from Kasting, Whitmire & Reynolds,
["Habitable Zones around Main Sequence Stars"](https://en.wikipedia.org/wiki/Circumstellar_habitable_zone)
(*Icarus*, 1993) — one of the foundational papers in the field, still the
usual starting point hobbyist and research habitable-zone calculators
alike build from. Earth's own orbit (1 AU) sits inside Sol's zone by
construction (Sol reads 0.9535–1.3736 AU).
