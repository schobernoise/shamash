---
tags:
title: Moon.height_observer
cover:
draft:
updated: 2026-12-11T19:36:42
---
Eye height of an observer standing on this moon. `shamash map blender` puts
a camera at this height above the moon's surface, in a scene of its own,
looking at the horizon: from there the planet hangs in the sky, and the star
rises and sets once per orbit, since the moon is assumed tidally locked.

Optional. A moon without one uses its planet's
[[development/definitions/properties/Planet/height_observer|`height_observer`]], so a world file
only needs it for a differently sized observer. A human: roughly
1.7-1.8 m.
