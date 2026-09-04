# Star.radius (computed)

The star's radius, in solar radii (Sol = 1 R☉ = 695,700 km).

**Computed, not an input.** In the original spreadsheet you'd type this in
directly. Here it's derived from `mass` alone, via Artifexian's simplified
main-sequence relation:

```
R / R☉ = (M / M☉) ^ 0.8   if M < 1 M☉
R / R☉ = (M / M☉) ^ 0.57  if M ≥ 1 M☉
```

That's a ratio in, ratio out relation — the mass is divided by the solar
mass first, and the result multiplied by the solar radius, so a value
handed in as kilograms rather than solar masses would silently blow up
(this was a real bug here early on: a radius of ~10¹⁷ "meters", a
temperature of 0.35 K, and a `star_class` that raised outright).

## Accuracy

Sol lands almost exactly on target: 1.000 R☉. The relation loosens toward
the ends of the main sequence — a 0.5 M☉ star gives 4152 K against a real
~3800 K — because it's a deliberately simplified model, not a bug.
