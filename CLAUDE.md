# CLAUDE.md

The shamash monorepo since 2026-10-21: `core/`, `orogen/`, `gui/` and `server/` were the repos shamash-core, shamash-orogen, shamash-gui and shamash-server, merged with their histories (each one's last commit before the merge moves it into its directory, so `git log --follow` reaches past it). Each directory keeps its own pyproject.toml, Makefile, README and CLAUDE.md; read the package's CLAUDE.md before working in it. naturedynamics stays a separate repository at `~/Dev/projects/naturedynamics`. `desktop/` (since 2026-11-07) is the frontend: Electron + Angular, and since 2026-11-19 also what the server's image serves in a browser; it replaced `server/web` (React), which is deleted. See its CLAUDE.md.

- **Remotes**: `origin` (`ssh://git@dev.fs.or.at:2222/schobernoise/shamash.git`) takes every commit; `codeberg` (`ssh://git@codeberg.org/schobernoise/shamash.git`, public) only tagged releases. Tags go to both. Ask before every commit, tag, push and publish.
- **Tags** carry the package: `core-v*`, `orogen-v*`, `server-v*`, `web-v*` (the old shamash-web, history only); a plain `v*` is a release of the executables built from `gui/`. The old tags were recreated with their messages and dates under these names.
- **The old repos** (with core's other branches and a stash) are kept untouched in `~/Dev/projects/shamash-split/`; only each `main` came over.
