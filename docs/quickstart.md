---
tags:
title: Quickstart
cover:
draft:
updated: 2026-12-13T16:00:00
---

A project is started from the Earth template, a planet preset or an empty seed world. This page covers installation, the welcome screen and the first build.

## Installation

- Installers are attached to every `desktop-v*` release on [Codeberg](https://codeberg.org/schobernoise/shamash/releases): an AppImage for Linux x64 (glibc 2.34 or newer), an installer for Windows x64 and a dmg for macOS on Apple silicon. They are unsigned.
- shamash-server is packed inside the app. No account is required.
- The app keeps its configuration, log and cache in `~/.config/shamash-desktop/` on Linux.
- The same interface runs in a browser, served by shamash-server's Docker image.
- The command line is installed with `pip install shamash-core`; see the [[guides/cli-guide|command-line guide]].
- Inkscape, QGIS and Blender (5.0 or newer) are optional. They are found in their install folders, on `PATH`, or where `INKSCAPE`, `QGIS_PYTHON` and `BLENDER` point.

## The welcome screen

- With no project open, the window shows **New project…**, **Open project…**, **Get started…**, six template cards and **Recent**.
- **Open project…** opens a folder that holds a `world.yml`.
- **Get started…** opens the [[guides/general-guide|Guide]].
- **Recent** lists the last project folders.

## The Earth template

- The **Earth** card holds 250 million years of plates, real relief and cities.
- The template (about 331 MB) is downloaded once from Codeberg into `$XDG_CACHE_HOME/shamash/templates/`. It is the only download shamash makes.
- An empty folder is chosen, then the galaxy, solar system, planet and moon are named. **Create the project** unpacks the template.
- The project opens in Σ on the star, with every layer built and the Local Group added.
- When the template was built by another orogen version, its 50 snapshots are rebuilt first (about 7 min); otherwise it opens in about 23 s.

## Planet presets

- Five cards start a generated planet: **Desert planet** (hot and dry, two thirds land), **Hothouse planet** (like Venus, its oceans boiled off), **Ice planet** (a snowball, ice from pole to pole), **Ocean planet** (islands in a world ocean) and **Jungle planet** (hot and wet, rainforest around the equator).
- After a folder and names are chosen, the preset's world and maps are written, the plates are generated and every layer is built.
- A preset world is generated, never sampled from real data.

## New project…

- An empty folder is chosen; its name becomes the world's name.
- The galaxy, solar system, planet and moon are named (Milky Way, Sol, Earth and Moon by default).
- The map width is set under **show advanced settings**: 10 000 px by default, at least 512; moons get 4096.
- `world.yml` is written with the seed world and one map per body. Nothing is built yet, and the project opens in Σ on the star.

## The first build

- In φ, Tectonics comes first: its hammer generates the starting plates, their motion and continents.
- **+** beside play plans the next snapshot, and **Apply** computes it.
- Each layer's hammer builds that layer for the snapshot under the playhead; **Build…** in the logo menu runs every step in order.
- While a build runs, the map is locked, and the bar and the Log show the step and its progress.
- A layer not built yet shows a preview.
- Finished maps are exported through **Export** in the top bar: QGIS project, Blender scene, Inkscape SVG, Photoshop PSD, PNG images and video.

## See also

- [[guides/general-guide|Guide]], [[concepts/snapshots|Snapshots]], [[concepts/previews|Previews]], [[user-interface/export|Export]], [[user-interface/settings|Settings]].
