---
tags:
title: Settings.keep_removed_snapshots
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
What removing a snapshot does. A snapshot is the planet at one moment,
named by its body and its star's age in years (`earth-4800000000`), and
the layers built for it (terrain, climate, hydrology, deserts, networks,
texture) belong to it. Removing a snapshot removes its folder in
`snapshots/` and those builds together; removing the latest motion
removes it with every snapshot after the present that is left.

- **0** (the default): they are deleted.
- **1**: they are kept beside the project, renamed to `<name>.removed`
  (`snapshots/earth-4950000000.removed`, `terrain/earth-4950000000.removed`), so they can be
  restored by hand. A later removal of the same snapshot replaces them.

## How it's used here

Read by `shamash.services.snapshots.discard`, which removes a snapshot
(`shamash map snapshot --remove`, and the snapshots after a present moved
back with `shamash map extend --remove-snapshots`), and by
`shamash.services.snapshots.remove_latest`, which removes the latest
motion.
