# Planet.greenhouse_effect

**This is an effective emissivity, not a "how strong is the greenhouse
effect" dial — and it runs backwards from what the name and the original
spreadsheet both suggest.** This is the single easiest thing on this whole
page to get backwards, so read carefully before typing a number in.

- **1.0** = a bare blackbody with **no** greenhouse warming.
- **Lower values are warmer** — less of the absorbed flux escapes back to
  space.
- Earth = **0.615**.

The original spreadsheet's `greenhouse_effect` cell runs the opposite
direction (0 = none, higher = stronger, with Earth around 1 on a 0-500
scale). This app's field is passed straight into a variant of the
[planetary equilibrium temperature](https://en.wikipedia.org/wiki/Planetary_equilibrium_temperature)
formula as an emissivity ($\varepsilon$):

$$
T = \left(\frac{S(1 - A)}{4\varepsilon\sigma}\right)^{1/4}
$$

where $S$ is `main_star_apparent_brightness` and $A$ is `albedo_bond` —
so **do not port a spreadsheet greenhouse value here directly**, it will
produce the wrong-direction result. Earth's real emissivity-style value,
0.615, is the number to start from and scale against.

## How it's used here

`surface_temperature` = a function of stellar flux (at perihelion and
aphelion), `albedo_bond`, and this field. Earth models to 289 K (256 K
with no greenhouse effect at all), against a real ~288 K.
