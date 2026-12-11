---
tags:
title: Mantle Convections
cover:
draft: true
updated: 2026-12-11T20:00:00
---
## Facts

### What it is
- The physics of a body's mantle, held by its `Tectonics` companion entity: how much heat it makes, how hard it convects, how fast its plates move and whether its lithosphere breaks into plates at all.
- Generated plates are drawn from it: the convection degree sizes the pattern, the plate speed scales the motion, the regime decides between plates and a single lid; see [[calculations/tectonics|tectonics]].
- Scaled from Earth throughout: every number below is Earth's value times a ratio.

### Inputs
- The Planet's radius, mass, core (`core_mass_fraction`, `core_density`), `mantle_density` and surface gravity; its star's `current_age` as the body's age.
- Tectonics fields: `mantle_viscosity` (default 1e21 Pa·s), `radiogenic_abundance` (default 1, Earth's), `yield_stress` (default 100 MPa), `continental_fraction` (default 0.3).
- A Moon cannot hold one: it has no core fields.

### How it works (shamash-core `Tectonics`, naturedynamics `convection`)
1. Mantle depth: d = R − R_core.
2. Radiogenic heating: U-238, U-235, Th-232 and K-40 decaying exponentially back from Earth's present concentrations to the body's age, times `radiogenic_abundance` (Turcotte & Schubert, *Geodynamics*, table 4.2; abundances after McDonough & Sun 1995).
3. Temperature contrast: boundary-layer scaling (Nu ∝ Ra^1/3) balanced against the radiogenic heat per m² of surface, ΔT = 1300 K × (q/q⊕)^3/4 × (η ρ⊕ g⊕ / (η⊕ ρ g))^1/4.
4. Rayleigh number: Ra = ρ g α ΔT d³ / (κ η), α 3e-5 /K, κ 1e-6 m²/s (Turcotte & Schubert, ch. 6).
5. Surface heat flux: q = Nu k ΔT / d, Nu = (Ra / 1100)^1/3, k 4 W/(m K).
6. Plate speed: the boundary-layer velocity (κ/d) Ra^2/3, scaled from Earth's 50 mm/yr: u = 50 mm/yr × (d⊕/d) × (Ra/Ra⊕)^2/3.
7. Convection degree: l = 2πR / (2 × 1.5 d), cells 1.5 times as wide as the mantle is deep.
8. Tectonic regime: the convective stress η u / d against the `yield_stress`, both relative to Earth's; mobile lid where the stress reaches 0.6 of Earth's ratio, stagnant lid otherwise (after Moresi & Solomatov 1998).
9. Flow field for generated plates (orogen `plates.generate`): v = −grad φ + `ROTATIONAL_SHARE` r × grad ψ, a Helmholtz split into poloidal and toroidal flow, φ and ψ fractal noise on the sphere at a frequency set by the convection degree; upwellings at φ's maxima, the flow runs to its minima.
10. Plates from the flow: the Morse-Smale complex of φ gives one piece per (source, sink) pair; neighbours with the most similar fitted rotations merge until round(k × degree²) plates remain (14 at degree 5); plates too large are split; microplates seeded with N(>A) ∝ A^−exponent (Bird 2003).
11. Motion per plate: the rigid rotation that best fits the flow over it (a 3×3 linear system plus a penalty on spin), scaled to an area-weighted mean of the plate speed and capped.
12. Continents gather over downwellings (Gurnis 1988): finer noise minus a pull towards φ's minima, thresholded at the area that gives `continental_fraction`.
13. Convection wells: hand-placed upwellings and downwellings blend the potential towards ±3.5 with a weight exp(−(d/σ)²), σ = 90°/degree (18° for Earth), so each is a maximum or minimum wherever placed; plates and continents follow.

### Output
- Readouts on the entity: `mantle_depth`, `radiogenic_heating`, `mantle_temperature_contrast`, `rayleigh_number`, `surface_heat_flux`, `plate_speed`, `convection_degree`, `tectonic_regime`.
- For generated plates: `plates.json` (radius, degree, plate speed, continental fraction, duration, regime), the seed plates and continents, `convection.asc` (the potential, which [[calculations/terrain|terrain]]'s uplands read) and `flow.geojson`.

### Numbers
- Earth: Ra about 4e7 (convection begins near 1e3); surface heat flux about 60 mW/m² against a measured ~70 from the mantle (~90 at the surface with the crust's own heat); radiogenic heating 5.0e-12 W/kg, about 20 TW for the whole mantle, almost five times as much at formation; convection degree 5.
- Mars comes out stagnant lid; Venus stagnant once its lithosphere is taken three times as strong as Earth's.
- Generated Earth (degree 5, 1°, seed 0): 53 plates (16 large), the largest 18.8 % of the surface, 8 over 4 %, 16 continents on 29.3 %; 2.7 s, 0.2 s at 4°. Bird 2003's Earth: 52 plates, about 7 over 4 %, the Pacific about 20 %.
- Mean generated plate speed 46.2 mm/yr for 49.3 asked, 13 of 53 plates capped.
- With wells at (−60°, 20°) up and (60°, −30°) down, the flow 6–18° around them runs outward with share 1.00 and 0.00; the potential's maximum lands at (−61°, 19°).

### Limits
- The flow field is surface noise, not a mantle simulation: plates only come out of 3D convection with a yielding lithosphere (Tackley 2000), which takes hours; Hager & O'Connell's flow kernels are the named upgrade.
- The temperature contrast carries Earth's Urey ratio (~0.5: Earth loses about twice the heat its isotopes make) over to every body.
- The 1.5 cell aspect ratio is an estimate, not a derivation.
- The regime is a heuristic: the real transition also depends on water, history and how the lithosphere weakens.
- A stagnant lid gets one plate with no motion and a warning.
- Hand-placed wells are not used when plates are fitted to drawn land; that fitting places its own downwellings in the open ocean and an upwelling under a supercontinent.
- The seed Earth's mantle is 2880.7 km deep (computed, 2026-12-11); the field description in `tectonics.py` says 2890 km.
- Generated coastlines are ragged and plate edges keep some of the grid's staircase.

### Where the facts come from
- `core/src/shamash/models/planetary/tectonics.py`; the property pages under `docs/development/definitions/properties/Tectonics/`.
- `orogen/CLAUDE.md`: *Generated plates*, *Convection wells*, *Fitted plates*, `plates.py`, `fitting.py`.
- `core/CLAUDE.md`: *Generated plates*, *Convection wells and reconstruction frames*.

Properties and sources: [[development/definitions/properties/Tectonics/rayleigh_number|rayleigh_number]], [[development/definitions/properties/Tectonics/surface_heat_flux|surface_heat_flux]], [[development/definitions/properties/Tectonics/plate_speed|plate_speed]], [[development/definitions/properties/Tectonics/convection_degree|convection_degree]], [[development/definitions/properties/Tectonics/tectonic_regime|tectonic_regime]].
