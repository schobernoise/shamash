---
tags:
title: Hydrology
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The settings of the hydrology layer, kept per body in its map.yml.

| setting | default | unit | range | what it does |
|---|---|---|---|---|
| river_discharge | 50.0 | m³/s | 10 – 5000 | Smallest discharge that is drawn as a river. Lower draws more, smaller rivers. |
| area | 0 | fid |  | Only inside this area of the body's areas.gpkg; 0 is everywhere. |
