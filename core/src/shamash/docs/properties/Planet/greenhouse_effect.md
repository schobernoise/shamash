# Planet.greenhouse_effect (computed)

**This is an effective emissivity, not a "how strong is the greenhouse
effect" dial, and it runs backwards from what the name and the original
spreadsheet both suggest.**

- **1.0** = a bare blackbody with **no** greenhouse warming: a planet without
  an atmosphere.
- **Lower values are warmer**: less of the absorbed flux escapes back to
  space.
- Earth = **0.615**.

It goes straight into a variant of the
[planetary equilibrium temperature](https://en.wikipedia.org/wiki/Planetary_equilibrium_temperature)
formula as an emissivity ($\varepsilon$):

$$
T = \left(\frac{S(1 - A)}{4\varepsilon\sigma}\right)^{1/4}
$$

where $S$ is `main_star_apparent_brightness` and $A$ is `albedo_bond`.

## Where it comes from

Since round C (2026-11-25) it is **computed from the planet's atmosphere**,
no longer typed in. A two-stream grey atmosphere warms the ground as
$T_s = T_{eq}\,(1 + \tau/2)^{1/4}$ (arXiv:2301.03466, eq. 3f, after Catling &
Kasting 2017), which is the formula above with

$$
\varepsilon = \frac{1}{1 + C\,\tau/2}
$$

where $\tau$ is the atmosphere's `infrared_optical_depth` (water vapour and
CO₂) and $C = 2.193$ is **one calibration factor, fitted** so the seed Earth
keeps the 289 K it had before: the grey coefficients alone give Earth about
273 K. Raising the pressure or the CO₂ or water vapour share now warms the
planet; nitrogen, oxygen, argon and methane do not.

A world file that still sets `greenhouse_effect` has the value ignored, like
any other computed value in an export.

The original spreadsheet's `greenhouse_effect` cell runs the opposite
direction (0 = none, higher = stronger), so a spreadsheet value means nothing
here.

## How it's used here

`surface_temperature` = a function of stellar flux (at perihelion and
aphelion), `albedo_bond`, and this value. Earth models to 289 K (256 K with no
greenhouse effect at all), against a real ~288 K.
