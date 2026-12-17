---
tags:
title: Moon.brightness (computed)
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
Apparent brightness of reflected starlight, seen from `parent_planet`.

**Currently broken in practice**: this relies on `position`, which
nothing in the app populates today (see `position`) — both this moon and
its parent planet default to the same empty coordinate, so the distance
between them comes out as zero and this raises `ZeroDivisionError` rather
than computing a real value. Fixing it would need either populating
`position` from orbital elements, or reworking this to use
`semi_major_axis` the way `tidal_force` does.
