---
tags:
title: Galaxy.distance_from_home (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The straight-line distance from this galaxy to the home galaxy, the one whose
`solar_systems` is not empty, in kpc:

$$
d = \sqrt{(x - x_h)^2 + (y - y_h)^2 + (z - z_h)^2}
$$

It is missing when no galaxy holds the world's stars, or when more than one
does, since a world with solar systems in several galaxies has no single home
yet. For the Local Group it gives the Galactocentric distances of McConnachie
2012 to within 1 kpc: 787 kpc to Andromeda, 50 kpc to the Large Magellanic
Cloud.
