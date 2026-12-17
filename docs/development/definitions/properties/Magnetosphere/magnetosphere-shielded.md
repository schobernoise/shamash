---
tags:
title: Magnetosphere.shielded (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Whether `magnetopause_standoff` clears the body's own `radius`:
$R_{\text{mp}} > R_{\text{body}}$. **False** means the magnetopause
collapses inside the surface and the stellar wind strikes the atmosphere
directly — the Venus/Mars case, where an atmosphere
[erodes](https://en.wikipedia.org/wiki/Atmospheric_escape) over
geological time rather than persists.

A frozen core (`core_liquid_fraction` = 0) drives `magnetic_moment` to
zero and this to `False` regardless of anything else. A slow, Venus-like
`rotation_period` alone can drop the surface field enough to matter too —
from Earth's 28.9 µT down to 0.12 µT in that case.
