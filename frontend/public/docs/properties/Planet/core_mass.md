# Planet.core_mass (computed)

Mass of the metallic core: `mass × core_mass_fraction / 100`. Raises
`MissingModelDataError` if no core is modelled (any of
`core_mass_fraction`/`core_density`/`core_liquid_fraction` unset).
