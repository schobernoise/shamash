# Atmosphere.infrared_optical_depth (computed)

How opaque the air column is to the infrared the ground radiates, in the
simplest model there is: a **grey** atmosphere, one optical depth for all
infrared wavelengths. Each greenhouse gas adds

$$
\tau_i = \frac{k_i\,p_i\,m_i}{g\,m}
$$

with $k_i$ the gas's mass absorption coefficient, $p_i$ its partial pressure
(its share of `atm_composition` times `atmospheric_pressure`), $m_i$ its molar
mass, $m$ `atm_molar_mass` and $g$ the parent body's `surface_gravity`
(Pujol & North 2003, eq. 7,
[doi:10.3402/tellusa.v55i4.12101](https://doi.org/10.3402/tellusa.v55i4.12101)).

Two gases count, with Pujol & North's coefficients:

| gas | $k$ (m²/kg) | note |
| --- | --- | --- |
| water vapour | 0.01 | outside the 8–12 µm window (after Ingersoll 1969) |
| CO₂ | 0.05 | chosen for about 2 K per doubled CO₂ on Earth |

**Methane and every other gas are left out** until a published grey
coefficient is found. Earth's column: 0.257 from water vapour, 0.314 from CO₂,
0.571 together.

The planet's `greenhouse_effect` is computed from this.

## Limits

Grey is crude: the real infrared spectrum has a window between 8 and 12 µm
where water vapour hardly absorbs, and bands that saturate. The coefficients
are fixed, with no dependence on temperature or pressure, and water vapour is
the share you give, not what the temperature would evaporate. Grey models
are known to overestimate thick atmospheres such as Venus's.
