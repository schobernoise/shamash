# Settings

**Default values** are the simulation defaults the server uses when it creates orbits and moons, saved in its `config.yml` (in the app, `~/.config/shamash-desktop/`):

- [default moon orbit slots](../properties/Settings/default_moon_orbit_slots.md)
- [default Laplace resonance ratio](../properties/Settings/default_laplace_resonance_ratio.md)
- [default first moon orbit radius](../properties/Settings/default_first_moon_orbit_radius.md)
- [keep removed snapshots](../properties/Settings/keep_removed_snapshots.md)

**Save** writes them; **Revert** goes back to what is saved. A value the server refuses is named with its reason.

**Application** settings are kept by the app on this computer:

- **Drop shadows** turns the raised and sunk shadows of cards and buttons on or off.
- **Verbose log** makes builds report every sub-step: the engine's debug lines and every line the algorithms print. Off, the Log shows what each step did, its warnings and its errors.
- **System notifications** show a finished build (succeeded or failed) and every error as a notification of the system while shamash is not in front. The first time it is turned on, the system or the browser asks to allow them.
