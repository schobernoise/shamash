---
tags:
title: Star.radius (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The star's radius, in solar radii (Sol = 1 R☉ = 695,700 km).

**Computed, not an input.** In the original spreadsheet you'd type this in
directly. Here it is interpolated (log-log) by `mass` from
[Mamajek's table of dwarf stars](https://www.pas.rochester.edu/~emamajek/EEM_dwarf_UBVIJHK_colors_Teff.txt)
([Pecaut & Mamajek 2013](https://doi.org/10.1088/0067-0049/208/1/9), version 2022.04.16),
the same rows as `luminosity`, and grows with age:

$$
R = R_{\mathrm{table}}(M) \sqrt{\frac{L}{L_{\mathrm{table}}(M)}}
$$

So a star that brightens grows, and its `temperature` stays. The Sun goes from
0.85 R☉ at birth to 1.37 R☉ at 10 Gyr;
[Schröder & Smith 2008](https://arxiv.org/abs/0801.4031) give 0.89 and 1.37 in
their Table 1, with a temperature that changes by about 3 %.

| Mass (M☉) | Radius (R☉) at 4.6 Gyr |
| --- | --- |
| 0.0898 | 0.120 |
| 0.5 | 0.501 |
| 1 | 1 |
| 7 | 5.5 (past its life; 4.0 before) |

The table ends at 59 M☉ and 13.4 R☉. Up to 150 M☉ the radius is extrapolated
at a constant temperature of 44,900 K.
