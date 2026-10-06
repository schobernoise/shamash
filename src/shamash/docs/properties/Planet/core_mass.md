# Planet.core_mass (computed)

Mass of the metallic core:

$$
M_{\text{core}} = M \cdot \frac{f_{\text{core}}}{100}
$$

Raises `MissingModelDataError` if no core is modelled (any of
`core_mass_fraction`/`core_density`/`core_liquid_fraction` unset).
