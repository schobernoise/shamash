---
tags:
title: Quickstart
cover:
draft: true
updated: 2026-12-11T20:00:00
---
## Facts

### Install
- The desktop app is an Electron app with shamash-server packed inside; the Linux build is an AppImage (`shamash-desktop-<version>-x86_64.AppImage`, runs on glibc 2.34+).
- Released AppImages are on Codeberg (`codeberg.org/schobernoise/shamash`, releases `desktop-v*`); the newest AppImage is desktop-v0.3.3 (0.4.2 got none; the next comes with the release after the app review).
- The app keeps its files (`config.yml`, `shamash.log`, Electron's cache) in `~/.config/shamash-desktop/`.
- The same interface runs in a browser, served by shamash-server's Docker image.
- The command line comes with `pip install shamash-core`; see [[guides/cli-guide|CLI Guide]].
- Inkscape, QGIS and Blender (5.0 or newer) are optional; shamash finds them in their install folders or on `PATH`, or where `INKSCAPE`, `QGIS_PYTHON` and `BLENDER` point.

### First launch: the welcome screen
- With no project open the window shows the welcome screen: the logo, **New project…**, **Open project…**, **Get started…**, the template cards and **Recent**.
- **Open project…** opens a folder that holds a `world.yml`.
- **Get started…** opens the [[guides/general-guide|Guide]].
- **Recent** lists the last project folders.

### The cards
- Six cards: **Earth**, **Desert planet**, **Hothouse planet**, **Ice planet**, **Ocean planet**, **Jungle planet**.
- Earth: "Our planet: 250 million years of plates, real relief and cities".
- Desert planet: hot and dry, two thirds land. Hothouse planet: like Venus, its oceans boiled off. Ice planet: a snowball, ice from pole to pole. Ocean planet: islands in a world ocean. Jungle planet: hot and wet, rainforest around the equator.

### The Earth template
- Its card first downloads the template (about 331 MB, from the Codeberg release `samples-v2`) into `$XDG_CACHE_HOME/shamash/templates/2`, once; the card shows "Downloading · n of m MB" and a bar; a failed download shows its reason and a click tries again.
- Then a folder is chosen; it must be empty.
- The New project sheet asks for names only (galaxy, solar system, planet, moon); **Create the project** unpacks the template as a job, with a bar and Cancel.
- The project opens with every layer built, the Local Group added, and Sol, Earth and the Moon under the names given; it opens in Σ on the star.
- When the template was built by another orogen version, its 50 snapshots are rebuilt first (about 7 min); otherwise it takes about 23 s.

### The planet presets
- A preset card chooses a folder, then opens the New project sheet titled "New project · <name>".
- **Create the project** writes the preset's world and maps, then runs Generate plates and, when that succeeds, a full build.
- A preset world is generated, never sampled from real data.

### New project…
- Choose an empty folder; the sheet shows its name as the world's name, with **Select…** to choose another.
- Name the galaxy, solar system, planet and moon (prefilled Milky Way, Sol, Earth, Moon); two names that give the same id disable Create, with the reason.
- **show advanced settings** holds the map width: 10 000 px by default, at least 512; moons get 4096.
- **Create the project** writes `world.yml` with the seed world under those names and one map per body, and opens Σ on the star.
- Without a preset the planet is generated with the seed world's settings and no sample data, and nothing is built.
- The Σ/φ switch appears once the project exists.

### First build
- In φ, Tectonics comes first: its hammer generates the starting plates, their motion and continents.
- **+** beside play plans the next snapshot, **Apply** computes it.
- Each layer's hammer builds it for the snapshot under the playhead; **Build…** in the logo menu runs every step in order.
- While a build runs, the map is locked; the bar and the Log show the step (e.g. step 4 of 15) and its progress.
- A layer not built yet shows a preview.
- Finished maps leave through **Export** in the top bar: QGIS project, Blender scene, Inkscape SVG, Photoshop PSD, PNG images, video.

### How it relates
- [[guides/general-guide|Guide]], [[concepts/views|Views]], [[concepts/layers|Layers]], [[concepts/snapshots|Snapshots]], [[concepts/previews|Previews]], [[user-interface/export|Export]], [[user-interface/settings|Settings]].

### Where the facts come from
- `desktop/src/app/pages/welcome.ts`, `desktop/src/app/state/presets.ts`, `desktop/src/app/shell/new-world-sheet.ts`.
- `desktop/CLAUDE.md`, v0.4.4-rc.3 (presets), v0.4.4-rc.6 (the Earth template), *New project flow*, *Packaging*; `desktop/README.md`, *Running it*.
- `core/CLAUDE.md`, *Planet presets*, *The Earth template on the welcome screen*; `server/CLAUDE.md`, *The Earth template*, *Presets*.
- `docs/guides/general-guide.md`, *1. A folder and a world* to *6. Build everything*, *Programs*; `docs/guides/cli-guide.md`, *What you need*; `core/README.md`.
