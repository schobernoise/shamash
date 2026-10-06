# Atmosphere.specific_gas_constant (computed)

The [specific gas constant](https://en.wikipedia.org/wiki/Gas_constant#Specific_gas_constant)
for this atmosphere's mixture — what `atmospheric_density` and
`sound_speed` both plug into the ideal gas law:

$$
R_{\text{specific}} = \frac{R}{\bar{M}}
$$

where $R$ is the universal gas constant and $\bar{M}$ is
`atm_molar_mass`. A heavier mixture (higher `atm_molar_mass`) gives a
smaller specific gas constant.
