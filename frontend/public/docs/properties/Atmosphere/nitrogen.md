# Atmosphere.nitrogen (computed)

N2 percentage of the atmosphere: `100 - sum(atm_composition.values())`.
Derived rather than input, matching the original spreadsheet's own
convention — nitrogen is conventionally reported as whatever balance is
left over after every other species is accounted for, not measured
directly.

From the spreadsheet: partial pressure of nitrogen should stay under
3 atm for a habitable Earth-like world.
