# shamash

A toolbox for building a physically modelled world: stars, planets, moons and their atmospheres, then the planet's plates, terrain, climate, rivers and cities, mapped in Inkscape, QGIS and Blender.

| Directory           | Package                                                                       | Description                                                   |
| ------------------- | ----------------------------------------------------------------------------- | ------------------------------------------------------------- |
| [`core/`](core)     | [shamash-core](https://pypi.org/project/shamash-core/)                        | the engine and the `shamash` CLI                              |
| [`orogen/`](orogen) | [shamash-orogen](https://pypi.org/project/shamash-orogen/)                    | terrain, climate, hydrology and network algorithms core calls |
| [`gui/`](gui)       | executables on [Releases](https://codeberg.org/schobernoise/shamash/releases) | the window that drives core                                   |
| [`server/`](server) | Docker image                                                                  | the HTTP API and its browser UI                               |

The physics formulas live in [naturedynamics](https://codeberg.org/schobernoise/naturedynamics), a forked and greatly extended physics library.

Each package has its own Makefile, README and CLAUDE.md.

## About

Ok, look. This project comes from my heart and I am very greatful that this was able to happen. This project started in 2019 as something completely different, now finally becoming the tool that it should be.

The initial idea was the impulse to see if I can create a language. But without climate and topography it didn't seem plausible to have people speaking stuff. I needed facts!

## Releases

Tags name the package they release: `core-v2026.6.0`, `orogen-v0.3.0`, `server-v2026.3.0`, `web-v2026.3.1` (the browser UI before it moved into `server/web`). A plain `v` tag, such as `v0.1.0`, is a release of the executables, attached to the [Releases](https://codeberg.org/schobernoise/shamash/releases) page. Until 2026-10-21 each package was its own repository; their history is all here.
