# Settings.keep_removed_snapshots

What removing a snapshot does. A snapshot is the end of a tectonic phase,
and the layers built for it (terrain, climate, hydrology, deserts,
networks, texture) belong to it. Removing the latest snapshot removes its
phase and those builds together.

- **0** (the default): they are deleted.
- **1**: they are kept beside the project, renamed to `<name>.removed`
  (`phase-3.removed`, `terrain/snapshot-3.removed`), so they can be
  restored by hand. A later removal of the same snapshot replaces them.

## How it's used here

Read by `shamash.services.snapshots.remove_latest`, which the desktop app
calls through shamash-server when the × under the latest snapshot is
confirmed.
