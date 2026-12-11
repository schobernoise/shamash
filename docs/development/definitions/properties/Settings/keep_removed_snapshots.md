---
tags:
title: Settings.keep_removed_snapshots
cover:
draft:
updated: 2026-12-11T19:36:42
---
What removing a snapshot does. A snapshot is the planet at one moment,
named by its body and its star's age in years (`earth-4800000000`), and
the layers built for it (terrain, climate, hydrology, deserts, networks,
texture) belong to it. Removing the latest snapshot removes its plate
motion and those builds together.

- **0** (the default): they are deleted.
- **1**: they are kept beside the project, renamed to `<name>.removed`
  (`tectonics/earth-4950000000.removed`, `terrain/earth-4950000000.removed`), so they can be
  restored by hand. A later removal of the same snapshot replaces them.

## How it's used here

Read by `shamash.services.snapshots.remove_latest`, which the desktop app
calls through shamash-server when the × under the latest snapshot is
confirmed.
