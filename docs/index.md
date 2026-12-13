---
tags:
title: Overview
cover:
draft:
---

Shamash is an open source stellar modelling engine and interface. It can be used for research, worldbuilding and education in the planetary sciences. These pages explain what it computes and how it is used; the app shows the same pages.

## Using shamash

- [[quickstart|Quickstart]]: installation, the welcome screen and a first project.
- [[guides/general-guide|Guide]]: the desktop app, from a new project to the maps.
- [[guides/cli-guide|Command-line guide]]: one planet end to end with the `shamash` command line.
- [[guides/drawings|Drawings]]: plates, continents, areas and cities drawn by hand, their format and what shamash checks.
- The app's views: [[user-interface/solar-system|solar system]], [[concepts/stellar-neighbourhood|stellar neighborhood]], [[user-interface/galaxy|galaxy]], [[concepts/snapshots|phases and snapshots]], [[user-interface/wells|convection wells]], [[concepts/previews|previews]], [[user-interface/export|export]], [[user-interface/settings|settings]].

## Computation

- Every field and computed property of every object (Galaxy, Star, Planet, Moon, Orbit, Atmosphere, Biosphere, Magnetosphere, Tectonics) and every simulation setting has a page, listed under [[development/definitions/properties/index|Properties]]. In the app, a property's name shows a short summary and a link to its page on hover, with the "descriptions" toggle on.
- The settings of each map layer are listed with their sources: [[development/definitions/layers/tectonics|tectonics]], [[development/definitions/layers/terrain|terrain]], [[development/definitions/layers/climate|climate]], [[development/definitions/layers/erosion|erosion]], [[development/definitions/layers/hydrology|hydrology]], [[development/definitions/layers/deserts|deserts]], [[development/definitions/layers/networks|networks]] and [[development/definitions/layers/texture|texture]].
- Every paper the formulas and algorithms come from is listed under [[development/definitions/sources|Sources]].
- The reconstruction, seafloor, plate boundaries, mountain building, elevation map and climate are described in [[development/shamash-orogen|the algorithms of shamash-orogen]].
- The methods paper (LaTeX, in German) is kept in `paper/` in the repository.

> [!info]
> The physics was originally adapted from Artifexian's spreadsheet *The WorldSmith 8.00*. Where shamash behaves differently, the property's page says so: several properties are computed that were manual inputs in the spreadsheet, and `greenhouse_effect` uses an inverted scale.

## For developers

- The HTTP API of shamash-server is described in [[development/shamash-server|shamash-server]].
- Each package has a README: [core](https://codeberg.org/schobernoise/shamash/src/branch/main/core/README.md), [orogen](https://codeberg.org/schobernoise/shamash/src/branch/main/orogen/README.md), [server](https://codeberg.org/schobernoise/shamash/src/branch/main/server/README.md), [desktop](https://codeberg.org/schobernoise/shamash/src/branch/main/desktop/README.md).

## Licence

- The text of these pages is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- The code is licensed under the [GNU Affero General Public License, version 3 or later](https://codeberg.org/schobernoise/shamash/src/branch/main/LICENSE).
