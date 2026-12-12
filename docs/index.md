---
tags:
title: Overview
cover:
draft:
---


## Screenshots

shamash builds a world from physics: stars, planets and moons, and from them the maps of a planet's plates, terrain, climate, rivers and cities. These pages explain what it computes and how to use it. They are written here, in `docs/`, and the app shows the same pages.

## Using shamash

- [[guides/general-guide|Guide]]: the desktop app, from a new project to the maps
- [[guides/cli-guide|Command-line guide]]: one planet end to end with the `shamash` command line
- [[guides/drawings|Drawings]]: the plates, continents, areas and cities you draw yourself, their format and what shamash checks
- The app's views: [[user-interface/solar-system|solar system]], [[concepts/stellar-neighbourhood|stellar neighborhood]], [[user-interface/galaxy|galaxy]], [[concepts/snapshots|phases and snapshots]], [[user-interface/wells|convection wells]], [[concepts/previews|previews]], [[user-interface/export|export]], [[user-interface/settings|settings]]

## Computation

- **Properties**: a page for every field and computed property of every object (Galaxy, Star, Planet, Moon, Orbit, Atmosphere, Biosphere, Magnetosphere, Tectonics) and the simulation settings, listed under [[development/definitions/properties/index|Properties]]. In the app, hover a property's name (with the "descriptions" toggle on) for a short summary and a link to its page.
- **Map layers**: the settings of [[development/definitions/layers/tectonics|tectonics]], [[development/definitions/layers/terrain|terrain]], [[development/definitions/layers/climate|climate]], [[development/definitions/layers/erosion|erosion]], [[development/definitions/layers/hydrology|hydrology]], [[development/definitions/layers/deserts|deserts]], [[development/definitions/layers/networks|networks]] and [[development/definitions/layers/texture|texture]], with their sources
- [[development/definitions/sources|Sources]]: every paper the formulas and algorithms come from
- [[development/shamash-orogen|The algorithms of shamash-orogen]]: the reconstruction, seafloor, plate boundaries, mountain building, the elevation map and the climate
- The methods paper (LaTeX, in German): `paper/` in the repository

The physics is grounded in Artifexian's spreadsheet *The WorldSmith 8.00*, adapted wherever shamash behaves differently: several properties are computed here that were manual inputs in the spreadsheet, and at least one (`greenhouse_effect`) uses an inverted scale. Where that is the case, the page says so.

## For developers

- [[development/shamash-server|The HTTP API]] of shamash-server
- Each package's README: [core](https://codeberg.org/schobernoise/shamash/src/branch/main/core/README.md), [orogen](https://codeberg.org/schobernoise/shamash/src/branch/main/orogen/README.md), [server](https://codeberg.org/schobernoise/shamash/src/branch/main/server/README.md), [desktop](https://codeberg.org/schobernoise/shamash/src/branch/main/desktop/README.md)


## Licence

The text of these pages is under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), shamash's code under the [GNU Affero General Public License, version 3 or later](https://codeberg.org/schobernoise/shamash/src/branch/main/LICENSE).
