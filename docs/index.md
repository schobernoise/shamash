---
tags:
title: Overview
cover:
draft: false
updated: 2026-12-17T12:36:00
---

Shamash is an open source stellar modelling engine and interface. It can be used for research, worldbuilding and education in the planetary sciences. These pages explain what it computes and how it is used; the app shows the same pages.

## Using shamash

- [[quickstart|Quickstart]]: installation, the welcome screen and a first project.
- [[general-guide|Guide]]: the desktop app, from a new project to the maps.
- [[cli-guide|Command-line guide]]: one planet end to end with the `shamash` command line.
- [[drawings|Drawings]]: plates, continents, areas and cities drawn by hand, their format and what shamash checks.
- The app's views: [[user-interface/solar-system|solar system]], [[stellar-neighbourhood|stellar neighborhood]], [[galaxy|galaxy]], [[snapshots|phases and snapshots]], [[wells|convection wells]], [[previews|previews]], [[export|export]], [[settings|settings]].

## Computation

- Every field and computed property of every object (Galaxy, Star, Planet, Moon, Orbit, Atmosphere, Biosphere, Magnetosphere, Tectonics) and every simulation setting has a page, listed under [[development/definitions/properties/index|Properties]]. In the app, a property's name shows a short summary and a link to its page on hover, with the "descriptions" toggle on.
- The settings of each map layer are listed with their sources: [[settings-tectonics|tectonics]], [[settings-terrain|terrain]], [[settings-climate|climate]], [[settings-erosion|erosion]], [[settings-hydrology|hydrology]], [[settings-deserts|deserts]], [[settings-networks|networks]] and [[settings-texture|texture]].
- Every paper the formulas and algorithms come from is listed under [[sources|Sources]].
- The reconstruction, seafloor, plate boundaries, mountain building, elevation map and climate are described in [[shamash-orogen|the algorithms of shamash-orogen]].

> [!info]
> The physics was originally adapted from Artifexian's spreadsheet *The WorldSmith 8.00*. Where shamash behaves differently, the property's page says so: several properties are computed that were manual inputs in the spreadsheet, and `greenhouse_effect` uses an inverted scale.

## For developers

- The HTTP API of shamash-server is described in [[shamash-server|shamash-server]].
- Each package has a README: [core](https://codeberg.org/schobernoise/shamash/src/branch/main/core/README.md), [orogen](https://codeberg.org/schobernoise/shamash/src/branch/main/orogen/README.md), [server](https://codeberg.org/schobernoise/shamash/src/branch/main/server/README.md), [desktop](https://codeberg.org/schobernoise/shamash/src/branch/main/desktop/README.md).

## Licence

- The text of these pages is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- The code is licensed under the [GNU Affero General Public License, version 3 or later](https://codeberg.org/schobernoise/shamash/src/branch/main/LICENSE).
