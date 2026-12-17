---
tags:
title: Atmosphere.sky_color (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Colour of the daytime sky from the ground, as `[[r,g,b], "#hex"]`. What
the Sky Color box on a Planet/Moon panel shows.

Single-scattered starlight: the direct beam loses a fraction to
[Rayleigh scattering](https://en.wikipedia.org/wiki/Rayleigh_scattering)
at each wavelength, and that light arrives from overhead instead:

$$
\text{scattered fraction} = 1 - e^{-\tau(\lambda)/\mu_0}, \qquad
\tau(\lambda) \propto \lambda^{-4}
$$

where $\tau(\lambda)$ is the column's Rayleigh optical depth (built from
the atmosphere's refractivity and column density) and $\mu_0$ the cosine
of the viewing angle (1.0, straight up, here). The $\lambda^{-4}$
dependence is the entire reason skies are blue: short wavelengths
scatter far more readily than long ones. The scattering fraction plays
the same role a surface reflectance plays elsewhere, which is why this
goes through the same colour pipeline as `plant_color`/`star_color`. Von
Kries adapted to the local star, so a redder sun doesn't simply make the
sky red — Rayleigh still tilts it bluewards *relative to* that star.

**The scattering spectrum is normalised to its own peak**, so this is a
hue and a saturation, not a brightness. Earth's zenith sky genuinely
scatters only ~12% of the beam at 550 nm; carrying that absolute fraction
through gives a correct but nearly black `#4B587D` — normalised, Earth
reads `#788CC4`.

Deliberately coarse: Rayleigh only, no ozone Chappuis band, no aerosols,
no multiple scattering, one number for the whole sky — so there is no
sunset. Raising `atmospheric_pressure` washes the sky toward white (a
90 atm column: `#FFF9F5`), which is the physically correct answer for a
saturated column.
