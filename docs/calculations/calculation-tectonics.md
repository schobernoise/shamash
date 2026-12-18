---
tags:
title: Tectonics
cover: "[[calculation-tectonics.webp]]"
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---

![[calculation-tectonics.webp]]
- The plate reconstruction: plates and continents drawn (or generated) at one moment, turned rigidly about their Euler poles to the [[snapshots|snapshot]]'s present, with the crust riding on them.
- Kinematic, not a simulation: each plate turns at a constant rate about one pole over the whole `duration`; collisions do not change the motion.
- Works per snapshot: `<body>/tectonics/temp` while one is drawn, then `<body>/tectonics/<body>-<years>`, the star's age at the snapshot; the present of one snapshot is the drawing of the next, and its crust goes with it.
- Its own reconstruction since 2026-10-16, replacing pygplates.

### Inputs
- The drawing: `plates.gpkg` (each plate with `direction`, `speed` and `spin`) and continents, or plates generated from the [[calculation-mantle-convections|mantle convection]], or plates fitted to drawn land.
- Settings: `duration`, `step`, `seed`, `resolution`, `drawn`.
- The previous snapshot's `next/` (plates, continents, `crust.npz`) for every snapshot after the first.

### Algorithm ([[shamash-orogen]] `reconstruction.build`, `crust.simulate`)
1. Motion: a plate's `direction`, `speed` and `spin` at its centre give one rotation vector ω; v = ω × c (Cox & Hart 1986).
2. Turning: each polygon is cut into 30° pieces, densified to 1°, turned by a Rodrigues rotation matrix; edges spanning more than 2° of longitude are split along their great circle; a ring that winds around a pole is closed through it; every rotation is composed with a 1e-6° turn so no edge passes exactly over a pole.
3. Joining: pieces are joined by snap rounding on a 1e-9° grid and folded into ±180°; slivers of imperfect snapping (under 10 % of the smallest plate they touch) are resolved without asking.
4. Frames: plates and continents every `step` Myr from `duration` to 0 Ma; each continent is split along the plates it lies on and carried by them; land on no plate stays fixed, with a warning.
5. Reverse run (`drawn` 1): the drawing is the snapshot's present and the plates are turned back from it to the start; see [[drawings#The reverse run|The reverse run]].
6. Next present (`next/`): overlaps go to the plate carrying more continent (oceanic crust is what subducts); gaps are new seafloor shared out along a mid-ocean ridge (Voronoi cells of points every 0.5° along the gap's edges); touching continents merge into one landmass each.
7. Crust (after Cortial et al. 2019): one sample per cell of an equal-area lattice at `resolution` (41 252 at 1°), each riding on its plate; every 2 Myr overlaps are resolved: ocean goes under continent, older ocean under younger; continent against continent is a collision, the subducted crust added to the overriding crust up to 70 km, the rest shared over the same plate's continent.
8. Ground no plate covers becomes ocean of age 0 on the plate beside it and rides away with it, so ages grow away from the ridges.
9. Thick crust thins back towards 35 km with an e-folding time of 25 Myr; lower crust thicker than 50 km flows (fully from 60 km) as a channel 15 km thick of 1e18 Pa s viscosity, after Clark & Royden 2000.

### Output
- `reconstructed/{plates,continents}_<t>Ma.geojson` every `step` Myr (also readable in GPlates with `rotations.rot`), `next/`, and the crust grids: continent or ocean, ocean age, thickness, and Myr since the last collision.
- [[calculation-terrain|Terrain]] builds its boundaries, roots and uplift from these.

### Numbers
- Against pygplates on a test world (19 plates, 200 Myr): overlap = gap at 0 Ma, 24.26 % of the surface (pygplates 24.26/24.33); plate areas conserved to 0.0014 % (pygplates lost up to 0.095 %); 4 s against 3.4 s.
- After the pole fixes, over 21 frames no plate differs from its drawn area by more than 0.10 %.
- Generating Earth's plates takes about 1 s at 5°, 3 s at 1° and 47 s at 0.5°; moving its crust through 200 Myr about 40 s at 1° and 3 min at 0.5°.
- About half the continental samples are consumed in 200 Myr (12 079 → 5 664 on a test world), most in the first 40 Myr, where generated plate boundaries cut through continents.
- Crust lost beyond 70 km for lack of room on the plate: 1.45 % and 0.03 % on two snapshots of a test world.
- Earth's history from Müller et al. 2019 (about 260 continent pieces a snapshot, simplified to 0.05°): 50 snapshots of 5 Myr in 7 min 43 s, 4.1–14.5 s each.
- In a reverse run the start is left unresolved: plates overlap and leave gaps of about 31–42 % of the surface each after 200 Myr; the 0 Ma frame matches the drawing to about 1e-6 of the surface.

### Limits
- Distances in the ridge sharing are planar lon/lat, so a ridge near a pole is skewed towards it, and a gap cut by the antimeridian is shared on each side separately.
- No single drawn edge may be wider than 180° of longitude: edges are read the short way round.
- The DEM is sensitive to small reconstruction differences: 1 % of cells moved by more than 500 m against pygplates, from boundary kinds flipping at a threshold.
- The crust keeps losing continental area (a test world: 14.3 % drawn land, 5.3 % continental crust at 0 Ma in a reverse run).
- Fitted plates are mostly capped in speed: mean 34.5 mm/yr on fitted Earth, 21 on a breakup, against 49.3 asked.
- The plates, boundaries and crust grids keep their simulated outlines; the coast warp lives in the DEM only.


 [[settings-tectonics|Tectonics settings]]

> [!info] Sources and Further Reading
> #### Sources
> - [Bird (2003)](https://doi.org/10.1029/2001GC000252)
> - [Gurnis (1988)](https://doi.org/10.1038/332695a0)
> - [Cortial, Peytavie, Galin & Guérin (2019), *Procedural tectonic planets*](https://doi.org/10.1111/cgf.13614)
> - [Clark & Royden (2000), *Topographic ooze: Building the eastern margin of Tibet by lower crustal flow*](https://doi.org/10.1130/0091-7613(2000)28%3C703:TOBTEM%3E2.0.CO;2)
> - [Perlin (2002)](https://doi.org/10.1145/566654.566636)
> 


