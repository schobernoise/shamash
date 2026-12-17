---
tags:
title: Settings.default_first_moon_orbit_radius
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
`semi_major_axis` (in metres) of the first slot when bulk-generating a
series of orbits, before `default_laplace_resonance_ratio` is applied to
space out the rest. Default: **5.0** — a placeholder value from before
this generator had any caller; the bulk generators
(`planet_orbit_generator`/`star_orbit_generator`) are not currently wired
into any UI flow, so this default has not yet been tuned against a real
use.

No direct equivalent in the original spreadsheet, which asks for each
orbit's distance individually rather than generating a whole series from
one starting radius.

## How it's used here

Only the two bulk generators read this. The single-orbit creation flow
(the web UI's "+ Orbit" button) always takes an explicit
`semi_major_axis` from the user instead.
