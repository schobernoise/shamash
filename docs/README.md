# shamash documentation

shamash builds a world from physics: stars, planets and moons, and from them the maps of a planet's plates, terrain, climate, rivers and cities. These pages explain what it computes and how to use it. They are written here, in `docs/`, and the app shows the same pages.

## Using shamash

- [Guide](guides/general-guide.md): the desktop app, from a new project to the maps
- [Command-line guide](guides/cli-guide.md): one planet end to end with the `shamash` command line
- The app's views: [solar system](app/solar-system.md), [stellar neighborhood](app/neighborhood.md), [galaxy](app/galaxy.md), [phases and snapshots](app/timeline.md), [convection wells](app/wells.md), [previews](app/previews.md), [export](app/export.md), [settings](app/settings.md)

## What it computes

- **Properties**: a page for every field and computed property of every object (Galaxy, Star, Planet, Moon, Orbit, Atmosphere, Biosphere, Magnetosphere, Tectonics) and the simulation settings, listed in the [sidebar](_sidebar.md). In the app, hover a property's name (with the "descriptions" toggle on) for a short summary and a link to its page.
- **Map layers**: the settings of [tectonics](layers/tectonics.md), [terrain](layers/terrain.md), [climate](layers/climate.md), [erosion](layers/erosion.md), [hydrology](layers/hydrology.md), [deserts](layers/deserts.md), [networks](layers/networks.md) and [texture](layers/texture.md), with their sources
- [Sources](sources.md): every paper the formulas and algorithms come from
- [The algorithms of shamash-orogen](orogen/algorithms.md): the reconstruction, seafloor, plate boundaries, mountain building, the elevation map and the climate
- The methods paper (LaTeX, in German): `docs/paper/` in the repository

The physics is grounded in Artifexian's spreadsheet *The WorldSmith 8.00*, adapted wherever shamash behaves differently: several properties are computed here that were manual inputs in the spreadsheet, and at least one (`greenhouse_effect`) uses an inverted scale. Where that is the case, the page says so.

## For developers

- [The HTTP API](server/api.md) of shamash-server
- Each package's README: [core](../core/README.md), [orogen](../orogen/README.md), [server](../server/README.md), [desktop](../desktop/README.md)

## Where the files go

`docs/` is the source. The builds copy from it: core packs `properties/` into its wheel (the server serves them at `/v1/docs/properties`), and desktop copies the pages into its build, where the docs viewer shows them.
