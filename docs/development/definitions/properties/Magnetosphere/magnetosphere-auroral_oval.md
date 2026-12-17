---
tags:
title: Magnetosphere.auroral_oval (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The (equatorward, poleward) edges of the auroral oval in magnetic latitude,
the ring around each magnetic pole where auroras are most often overhead.
The map template draws it around both poles, in the locked grid layer.

## How it's computed

The oval's poleward edge is the boundary of the polar cap, where the field
lines stop closing and open into the stellar wind. A dipole field line that
crosses the magnetic equator at distance L reaches the surface at magnetic
colatitude θ where

$$
r = L \sin^2\theta
$$

so the last closed line, the one crossing at `magnetopause_standoff`
R_mp, lands at

$$
\theta_{\mathrm{cap}} = \arcsin\sqrt{R/R_{\mathrm{mp}}}
$$

([arXiv:2511.16370](https://arxiv.org/abs/2511.16370) uses the same relation;
it is the textbook dipole field line). The equatorward edge is a fixed 5°
lower. That is a heuristic from Artifexian's 3–6°: no primary source for the
width was found.

Earth's magnetopause at 9.5 radii gives 66.1–71.1°. The observed oval runs
from ~67° at midnight to ~76° at noon (Feldstein 1963, as quoted in later
papers), so the model sits on its night side.

## What it leaves out

- **The day–night asymmetry.** The real oval is shifted towards midnight;
  this one is a circle about the pole, a long-time average.
- **The ring current.** It stretches the field lines and moves the oval
  equatorwards during storms.
- **Jupiter-type ovals.** These are driven by the planet's own rotating
  plasma, not the stellar wind, and sit much closer to the pole than the
  magnetopause rule allows. The rule is for Earth-like planets.

It is null for a body that isn't `shielded`: with the magnetopause below the
surface, nothing is closed and there is no oval.
