---
tags:
title: Star.luminosity (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
How much light the star emits, in watts (Sol = 1 L☉ = 3.828×10²⁶ W).

**Computed, not an input.** Derived from `mass` and `current_age` via
`naturedynamics.astrophysics.stellar.stellar_luminosity_by_age`:

$$
L = L_{\mathrm{table}}(M) \cdot \frac{1 + 0.4\,(1 - s_{\mathrm{typ}})}{1 + 0.4\,(1 - s)}
$$

## The table

$L_{\mathrm{table}}$ is interpolated (log-log) between 32 rows from
0.075 to 150 M☉ of
[Mamajek's table of dwarf stars](https://www.pas.rochester.edu/~emamajek/EEM_dwarf_UBVIJHK_colors_Teff.txt)
([Pecaut & Mamajek 2013](https://doi.org/10.1088/0067-0049/208/1/9), version 2022.04.16),
which lists the measured properties of real main-sequence stars. The Sun's
row is replaced by the Sun itself, so Sol reads exactly 1 L☉ at 4.6 Gyr. The
A stars between 1.61 and 2.18 M☉ are left out because their masses are out of
order, and the last row, 150 M☉, continues the slope of the rows from 35 to
59 M☉, the heaviest in the table.

| Mass (M☉) | Luminosity (L☉) |
| --- | --- |
| 0.0898 | 0.00064 |
| 0.5 | 0.041 |
| 1 | 1 |
| 1.5 | 5.6 |
| 7 | 2338 |

These are values at a star's typical age: 4.6 Gyr, or 46 % of its life if
that is shorter.

## Brightening with age

A star brightens while it burns hydrogen. The fraction is Gough's relation
for the Sun ([Gough 1981](https://doi.org/10.1007/BF00151270), as quoted in
[arXiv:1505.04881](https://arxiv.org/abs/1505.04881)), with the share of the
star's life lived in place of the age: $s$ is `current_age` over `max_age`,
capped at 1, divided by the Sun's own 0.46, and $s_{\mathrm{typ}}$ the same at
the typical age. Using the share of life for stars other than the Sun is this
model's assumption.

- A solar-mass star: 0.71 L☉ at birth, 1 at 4.6 Gyr, 1.89 at 10 Gyr.
- A star of 0.2 M☉ changes by 1.6 % over 10 Gyr, one of 0.5 M☉ by 5 %.
- Past `max_age` the luminosity stays where it is. A 1.5 M☉ star at 4.6 Gyr is
  past its life and reads 10.6 L☉.

## How it's used here

`luminosity` feeds `temperature` (via the Stefan-Boltzmann relation with
`radius`), `magnitude`, `habitable_zone` and the light every planet gets.
