---
tags:
title: Settings.preview_resolution
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The grid spacing, in degrees, of every preview of Tectonics, Terrain and
Climate: the preview of a layer not built yet at the present, and a Live
preview at a moment between snapshots. The default is 2°; it lies between
0.5° and 10° and must divide 180° into whole cells (0.5, 1, 2, 2.5, 3, 4, 5,
6, 9, 10 …). Hydrology, Deserts, Networks and Texture preview at 2000 px wide
whatever it is.

A finer value shows more and takes longer. A change makes every cached
moment stale: each is computed again the next time it is shown.

## How it's used here

Read by `shamash.services.previews.resolution`, which the map steps take
instead of their own resolution while they preview, and which is part of
each cached moment's fingerprint.
