# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

shamash is a toolbox for building a physically-modelled world (stars, planets, moons, atmospheres) for worldbuilding purposes. Calculations are speculative but grounded in real physics. `ressources/The WorldSmith 8.00 - Constructed World I 2025.xlsx` is the design reference this codebase is progressively porting into Python.

The project is early-stage and under active restructuring — expect stub methods (some deliberately raising `NotImplementedError` with a docstring explaining what's missing) and half-ported modules. Don't assume a stub or gap is something you introduced; check git history/blame before "fixing" what may be intentionally unfinished. A `NotImplementedError` carrying a docstring is scaffolding, not a bug.

`README.md` tracks the roadmap as a per-version checklist (currently mid-`v2026.0.2`, planning `v2026.0.3`). Check it before treating a gap as unplanned — several known rough edges are already queued there (unifying units handling, refactoring export/import, making habitability a probability instead of a bool, making apparent-brightness-style values computable at any orbital point).

## Setup and commands

```bash
git submodule update --init --recursive   # required: naturedynamics is a submodule, src won't import without it
make venv                                  # creates ./venv with uv (python 3.13), installs requirements.txt
venv/bin/python -m pip install -e .        # use this, NOT `make install` (see Known issues)
make run                                   # venv/bin/python -m shamash -p
./scripts/module_rename.sh OLD NEW         # renames the src package dir, updates pyproject.toml/Makefile refs
```

CLI flags (all optional, `cli.parse_args`):

```bash
venv/bin/python -m shamash                    # load src/shamash/data/default.yml (no stdout output)
venv/bin/python -m shamash -w PATH            # load a different world YAML instead
venv/bin/python -m shamash -e PATH            # also export the loaded world as YAML to PATH
venv/bin/python -m shamash -p                 # also print that same YAML to stdout
venv/bin/python -m shamash -i PATH            # copy the input world to PATH to seed a new world, then exit
venv/bin/python -m shamash -l                 # also log to settings.log_file
```

A plain run prints nothing — it loads the world and returns. `-p` writes the world to stdout through `Worldloader.dumps()`, the same renderer `-e` writes to a file, so the printed and exported forms are byte-identical and `shamash -p > world.yml` yields a file that loads straight back with `-w`. **Logging goes to stderr** precisely so that redirect stays clean; don't move it back to stdout.

`utils.helpers.print_yaml` does the writing, and its two branches both matter. On a terminal it syntax-highlights via `rich`; when stdout isn't a TTY it writes the raw string, which is what keeps the redirect byte-identical (rich would also drop colour when piped, but the explicit branch makes the guarantee obvious). It writes with `sys.stdout.write`, not `print` — `print` would append a second newline the exported file doesn't have. On the terminal branch it passes `crop=False, soft_wrap=True`: rich crops to console width by default, which in a narrow terminal silently truncates a full-precision float into a dump that still parses as YAML but holds different numbers; and rich's own word wrapping would insert real newlines mid-value, breaking the structure for copy-paste. Letting the terminal reflow whole logical lines avoids both. If you touch this, re-check it at 30 columns, not just at your own width.

Note the asymmetry: `BaseService.run(print_world=True)` defaults to printing when called as a library, but `cli.main` always passes the flag explicitly, so the CLI is silent unless `-p` is given.

**There is currently no test suite** — `tests/` and its `test_smoke.py` were deleted, and the Makefile's `test` target was removed with it (`test` still lingers in `.PHONY`). If you add tests back, `make format`'s `black src tests` already expects a `tests/` directory and fails without one.

No linter/type-checker is wired into `make`; `pyrightconfig.json` points pyright at `./venv` for `src` and `notebooks` for manual type-checking.

`pyproject.toml` splits dependencies: `dependencies` (`tomli`, `numpy`, `matplotlib`, `scipy`, `black`, `pyyaml`, `rich`) are what the main app needs; a `notebooks` extra (`omniastro`, `astropy`, `marimo`, `plotly`) is only for `notebooks/`. `requirements.txt` (used by `make venv`) mirrors the main-app list only — keep the two in sync by hand when adding a dependency.

`rich` is used only for `-p`'s syntax highlighting (`rich.console`/`rich.syntax`). Depend on `rich`, not `rich-cli` — the latter is the standalone `rich` command-line tool, which drags in `requests`, `textual`, `docutils`, `rich-rst` and their transitive deps, and pins `rich` to an old release, for a binary this project never calls.

### Known issues

These are live and verified — don't burn time rediscovering them:

- `make install` runs `pip install -e ".[dev]"`, but no `dev` extra exists in `pyproject.toml`, so it fails. Use `venv/bin/python -m pip install -e .`.
- `venv/bin/python -m pip install -e ".[notebooks]"` fails — `omniastro` isn't on PyPI under that name. Only affects notebook work.
- `cli.main` wraps everything in a bare `except Exception: return 1`, so **any** failure inside `BaseService.run` surfaces as a silent exit 1 with no traceback. When something goes wrong, call `BaseService().run(...)` directly in Python to see the real error.
- `venv/bin/black src` fails: the submodule's `naturedynamics/solutions/field_theory.py` contains a markdown code fence and doesn't parse. Format the app's own code with `venv/bin/black --extend-exclude 'naturedynamics/' src/shamash`.
- The venv's console scripts (`venv/bin/black`, `pip`, ...) hardcode an absolute shebang, so renaming or moving the _checkout directory_ breaks them with `bad interpreter`. `venv/bin/python -m <tool>` still works; the fix is a sed over `venv/bin/` or a fresh `make venv`.

## Architecture

**Package layout**: src-layout (`src/shamash/`), Python >= 3.12, setuptools.

**Entry flow**: `python -m shamash` → `__main__.py` → `cli.main()` → `parse_args()` → `settings.log_to_file` set from `-l` → `configure_logging()` → `BaseService.run(export_path=, input_path=, initialize_path=, print_world=)`. `run()` defaults `input_path` to `data/default.yml` resolved relative to the installed package (not cwd), loads it via `Worldloader`, then either copies it to `initialize_path` (returning early) or optionally exports to `export_path` and prints to stdout, and returns `god.world`.

All internal imports go through the installed package name, aliased once per module as `import shamash as mk` (see **Import conventions**). `python -m src.shamash` used to be a parallel way to run the app, but that created two module identities for the same files (`shamash.X` vs `src.shamash.X`), silently breaking `isinstance`/`god` registry lookups. Everything now goes through `shamash`.

The package was called `qworldcreator` until 2026-08-11; the rename touched the src directory, the submodule path, and every import. If you rename it again, `scripts/module_rename.sh` only moves `src/<pkg>/` and seds `pyproject.toml`/`Makefile` — it does **not** rewrite imports, the submodule bookkeeping (`.gitmodules` section name, `.git/modules/<name>`, the submodule's `.git` gitdir pointer), or `core/config.py`'s `log_file`. Re-run `venv/bin/python -m pip install -e .` afterwards: the editable install is an absolute path in a `.pth` file, and a stale one fails as `ModuleNotFoundError` for a package that is plainly right there.

**The `god` registry — how entities reference each other** (`models/god.py`): there is no `World` container class (an earlier `models/world.py` and `models/stellar/solarsystem.py` were deleted). A module-level singleton `god = God()` holds every entity in one flat dict (`god.world`, keyed by `_id`). Entities never hold direct references to each other — they store the _id string_ of related entities (`Planet.parent_star`, `Moon.parent_planet`, `Star.planets: list[str]`) and resolve them on demand via `god.summons(id)`, which raises `EntityDoesNotExistError` for unknown ids. `god.creates(entity)` assigns a fresh `uuid4` to `entity._id` (if unset) and registers it; `god.summons_all_of_type(cls)` queries by type. When adding a relationship between model classes, follow this id-then-`god.summons()` pattern rather than storing object references or adding a container type.

**Cross-entity values must be lazy `@property`, never computed in `__init__`/`__post_init__`.** This is the invariant that makes the `god` pattern work, and it is easy to break. `Worldloader._build_entity` builds each entity with `cls(**kwargs)` and `load` only registers it with `god.creates(entity)` _after_ the constructor returns — so during `__init__`/`__post_init__` the entity is not yet in `god.world`, and neither is any entity declared later in the YAML. Anything touching `god.summons()` at construction time therefore crashes with `ENTITY_DOES_NOT_EXIST`, either looking up its own `_id` or forward-referencing a sibling (in `default.yml`, `Planet(earth)` is declared before the `Orbit` it points at). `Planet` used to have a `__post_init__` that eagerly computed its `main_star_*`/tidal values and hit exactly this; it was converted to properties. **No model has a `__post_init__` today — keep it that way.** Lazy properties are also what the exporter and `__repr__` expect to find (see below).

**Loading/exporting a world — `data/default.yml` + `Worldloader`** (`services/world/service.py`): `default.yml` is the seed world. `world.entities` is a _list_, each item tagged with a `type` (`Star`/`Planet`/`Orbit`/`Moon`) and an `id`, plus that type's fields — either plain values (already SI, or dimensionless like `albedo_bond`) or `{value, unit}` pairs (`mass: {value: 1.0, unit: MSol}`). It used to be a dict keyed by type name, which silently dropped data whenever two entities shared a type (YAML mapping keys must be unique) — hence the list. Extending the seed data means adding another list item with a `type`, not a new top-level key. `load(path)` converts every `{value, unit}` pair to SI via `to_si(value, unit_from_symbol(symbol))`, constructs the matching model class with `id` passed through as `_id`, and registers each via `god.creates()`.

`BaseService.run` resolves the default seed path as `Path(__file__).resolve().parents[2] / "data" / "default.yml"` — that `parents[2]` counts from `services/base/`, so it breaks silently if the module ever moves to a different depth.

**The input schema is defined by the models, not by `default.yml`.** `default.yml` is just one example world; treating it as the reference for what a world file must contain was fragile. A world file only has to carry the fields whose metadata says `"required": True` — everything else is optional or computed on demand. `_build_entity` accepts any key matching a dataclass field (ignoring the rest, which is what lets a full export dump with all its computed properties re-load), then checks `missing_required_fields(cls, provided)` **before** calling the constructor and raises `MissingRequiredFieldError` naming the entity type, its id, and every missing field at once.

`required` is deliberately separate from "has no dataclass default", because the two disagreed. `Star.radius` defaulted to `0.0` and `Orbit.parent_celestial_object` to `""`; both loaded without complaint and then failed downstream — a `division by zero` in `temperature`/`density`, an `ENTITY_DOES_NOT_EXIST` in `orbital_period` — buried inside `<error: ...>` markers in the repr, so the world looked like it had loaded fine. Those two defaults are now gone. If you add a field that the physics genuinely needs, mark it `required` rather than giving it a placeholder default.

`dumps(world=None)` renders the world as a YAML string and is the single source of the serialized form — `export(path)` writes it to a file, `-p` writes it to stdout. Anything that needs the world as text should call `dumps()` rather than re-serializing, so the two can't drift.

The dump is a _superset_, not a mirror of `load()`: it serializes every dataclass field regardless of default, **and** every currently-computable `@property` across the MRO (temperature, luminosity, tidal forces, ...) via `AutoReprMixin.iter_computed_properties()`. A property that raises (a `NotImplementedError` stub, a `ZeroDivisionError` from an unset `position`) is omitted rather than written as an error marker. Re-loading that file only reconstructs fields each dataclass accepts as constructor args (`_build_entity` filters incoming keys against `dataclasses.fields(cls)`), so the extra computed keys are silently ignored — same as `load()` ignores unrecognized keys in hand-edited YAML.

**Units are declared at the declaration site, never in a lookup table.** Each dimensional field and property carries its own SI unit and preferred export unit, and the exporter converts generically. There is no `EXPORT_UNITS`/`COMPUTED_UNITS` dict and no `_unit_for` — an earlier version had exactly that, and the tables drifted out of sync with the models (a `hill_radius` entry for a field that existed on nothing; a `star_class` entry labelled `"Class"`, which is not a unit, crashing every export containing a `Star`). Don't reintroduce a central table.

- **Fields** use the stdlib dataclass metadata mapping: `mass: float = field(metadata={"si_unit": MassUnit.KG, "export_unit": MassUnit.MSOL, "required": True})`.
- **Properties** use `@PropertyMeta(si_unit=..., export_unit=...)` from `utils/decorators.py`, applied _under_ `@property` so it annotates the raw function before `property()` wraps it. It sets the attributes at decoration time (unlike `naturedynamics/utils/decorators.py`'s older `units` decorator, which only stamps them inside its wrapper — i.e. not until the function has been called once, useless for introspection).
- **Context-dependent units** pass a _callable_ as `export_unit`, taking the entity and returning a unit member. `orbit.orbital_distance_unit` is the one in use: `ASol` when `parent_celestial_object` resolves to a `Star`, `km` otherwise — matching how `default.yml` itself picks units for its two orbits. `Physical.mass` instead gets re-declared in each of `Star`/`Planet`/`Moon` (for `MSol`/`MEarth`/`MMoon`), which reads better than a callable; the dataclasses are `kw_only=True`, so re-declaring an inherited field is safe.
- Anything **undeclared exports plain** — that's the whole dimensionless set: `albedo_bond`, `greenhouse_effect`, `eccentricity`, `star_color`, `star_class`, and the booleans (`habitable`, `stable`, `star_supports_earthlike_life`), plus id/string fields and `position` (a 3-vector, not a scalar, and always empty today).

`_dump_value` reads those units via `field_units`/`property_units`, resolves a callable through `resolve_export_unit`, and calls `convert(value, si_unit, export_unit)` — element-wise for list/tuple values like `main_star_tidal_forces`'s (min, max) pair. `_to_plain` first normalizes Enum members to their `.value` and tuples to lists, recursively, because PyYAML's safe dumper refuses both (this is what lets `star_class` export as `[G, 2.9]` and `star_color` as its nested `[[r,g,b], "#hex"]`). `yaml.safe_dump`/`safe_load` use `allow_unicode=True` + explicit UTF-8 so unit strings like `kg/m³` round-trip as readable text.

When annotating something new, check what unit `naturedynamics` actually returns rather than assuming SI. The cautionary tale: `stellar.main_sequence_lifetime` returns **years** while `Star.current_age` is seconds, so `Star.max_age` multiplies by `constants.EARTH_ORBITAL_PERIOD` to stay comparable (the number was already scientifically right — only the unit was silently wrong). `Star.habitable_zone` had the same class of issue and now multiplies by `ASTRONOMICAL_UNIT` to return meters like every other distance.

**The unit vocabulary lives in the submodule** — `naturedynamics/naturedynamics/utils/units.py`. One `Enum` per physical dimension (`LengthUnit`, `MassUnit`, `TimeUnit`, `AngleUnit`, `DensityUnit`, `VelocityUnit`, `AccelerationUnit`, `PowerUnit`, `PressureUnit`, `EnergyUnit`, `TemperatureUnit`, plus `IdentityUnit`), whose members mirror the keys of the matching table in `conversions.py`. Per-family rather than one flat enum for two reasons: several symbols are reused across dimensions (`'g'` is gram _and_ standard gravity, `'C'` Coulomb _and_ Celsius, likewise `'F'`/`'T'`/`'c'`/`'gal'`) and Enum silently turns duplicate values into aliases; and it makes `convert` dimensionally safe for free, since converting a `MassUnit` to a `LengthUnit` is a type error rather than a nonsense number.

- `convert(value, from_unit, to_unit)` dispatches through `CONVERTERS` (enum class → the `conversions.py` function for that family; all 20 share a `(value, from_unit, to_unit)` signature). `to_si`/`from_si` are wrappers using `SI_BASE`.
- `unit_from_symbol("MSol")` is the reverse lookup for reading units out of YAML. Symbols claimed by two families must be resolved explicitly in `AMBIGUOUS_SYMBOLS`; `_build_symbol_index` raises at import time otherwise, so adding a unit can't quietly make lookups depend on declaration order.
- `IdentityUnit` (`mag`, `W/m²`, `m/s²/m`) covers quantities with no alternate form to convert to — the member exists only so the value can still be labelled.
- Astronomy-scale units are **not** a separate table: `MSol`/`MEarth`/`MMoon` live in `MASS_CONVERSIONS`, `ASol`/`RSol`/`REarth`/`RMoon` in `LENGTH_CONVERSIONS`, `Gyr`/`Myr`/`kyr` in `TIME_CONVERSIONS`, all sourced from `constants.py`. That keeps one factor table per dimension and lets the existing conversion functions handle them natively (a mixed astro table couldn't — `MSol` to `ASol` is meaningless).

**Domain model hierarchy** (`models/`):

- `models/existence.py`: `Metaphysical` (`_id`/name/description — `_id` left blank at construction, filled in by `god.creates()`), `Physical` (`mass` only), `Object` = `Metaphysical` + `Physical` + `position`, and `Concept` (abstract entities, typed via `utils.enums.ConceptType`). `Physical` deliberately does **not** declare `density` or `radius` — subclasses want one as a raw input and the other as a derived property (`Planet`/`Moon` take `density` and derive `radius`; `Star` takes `radius` and derives `density`), and a shared dataclass field would collide with a subclass `@property` of the same name (the generated `__init__` tries to assign it, which raises on a read-only property). All dataclasses are `kw_only=True, repr=False` and mix in `utils.autorepr.AutoReprMixin`, whose `__repr__` reflects both dataclass fields and every property across the MRO, rendering `<error: ...>` for any that raise rather than letting `repr()` crash. The MRO walk lives in `iter_computed_properties()` (yields `(name, value, error)`), shared by `__repr__` and export — reuse it if a third consumer needs "every computed value on an entity". Note it only walks `property`/`cached_property` descriptors on classes, never instance attributes, which is the other half of why eagerly-assigned values don't survive export.
- `models/stellar/`: `star.py`, `planet.py`, `moon.py`, `orbit.py`. `Star`/`Planet`/`Moon` subclass `Object`; `Orbit` subclasses `Metaphysical` only (an orbit has no mass). Model properties are thin wrappers that fetch inputs (via `self`/`god.summons()`) and call into `naturedynamics`. What stays inline is deliberately _not_ physics: `math.dist` between two `position` tuples, `math.pi * radius**2` for a cross-section, `Orbit.longitude_of_apoapsis`'s `(periapsis + pi) % (2*pi)` angle wrap. `Orbit.raan`/`true_anomaly`/`current_speed` raise `NotImplementedError` — `raan` isn't a stored field, and the other two need a current-time/epoch concept nothing tracks yet; don't compute values for these without first deciding whether adding that epoch concept is in scope.

  Angles are stored in **radians** everywhere and exported as `deg` — consistent across `inclination`, `longitude_of_periapsis`, `subsolar_longitude`, `longitude_of_apoapsis` and the `apparent_size` family. Degrees only exist at the YAML boundary.

  Several members are unit-bearing but structurally invisible to export/repr, because `iter_computed_properties` only walks zero-arg `property` descriptors: `Star.apparent_size`/`apparent_brightness`/`apparent_magnitude`/`distances_from_orbit` take an `observer_id`, `Moon.apparent_size`/`apparent_magnitude`/`eclipses_possible` take an optional observer, and `Planet.horizon_distance` is zero-arg but declared as a plain method rather than a property. `Planet`'s `main_star_*` properties exist precisely to give zero-arg, exportable wrappers around `Star`'s observer-taking methods.

- `models/planetary/athmosphere.py`: `Atmosphere` subclasses `Metaphysical`; not populated by the loader (no `Atmosphere` entries in `default.yml`). `atm_molar_mass`/`surface_density`/`probe_temperature`/`probe_pressure`/`probe_density` raise `NotImplementedError` — they need a species→molar-mass table and an altitude/atmospheric-profile model that exist nowhere in this repo or `naturedynamics`. `specific_gas_constant`/`sound_speed` call into `naturedynamics.thermodynamics.laws` but propagate that same error today via `atm_molar_mass`.

**Physics backend — `naturedynamics` submodule**: `src/shamash/naturedynamics` is a separate git repo vendored as a submodule; note the doubled path — the submodule's own package is also named `naturedynamics`, so imports look like `shamash.naturedynamics.naturedynamics.astrophysics.stellar`. It's a general physics formula library organized by domain (mechanics, quantum, relativity, thermodynamics, plasma, nuclear, electromagnetism, ...) plus `constants.py` (SI values, mostly hardcoded literals), `utils/conversions.py` (per-dimension factor tables and conversion functions) and `utils/units.py` (the typed unit enums described above).

Note that `conversions.py` is only half-tidy: 8 families expose a module-level table (`LENGTH_`, `MASS_`, `TIME_`, `TEMPERATURE_`, `ENERGY_`, `POWER_`, `PRESSURE_`, `ANGLE_CONVERSIONS`), and 3 more were promoted to module level for this app (`DENSITY_`, `VELOCITY_`, `ACCELERATION_CONVERSIONS`), but the remaining 9 (volume, area, force, frequency, voltage, current, charge, magnetic field, capacitance, inductance, resistance) still bury their table in a local variable inside the function, so they can't be introspected. Promote a table before relying on its keys. Temperature is the one non-multiplicative family — a 4×4 matrix of from→to lambdas, since the scales have offsets.

**Physics formulas belong only in `naturedynamics`, never inlined in `models/`.** If a model property needs a formula that isn't there, search _all_ domain folders first, not just the obviously-named one (sound-speed formulas exist in both `mechanics/sound.py` and `oscillations/acoustics.py`; photometry-adjacent constants hide in `applications/`), and only add if genuinely missing. This repo has added: `astrophysics/photometry.py` (new file — `angular_diameter`, `inverse_square_flux`, `absolute_magnitude`, `apparent_magnitude`, `reflected_luminosity`); `sphere_radius_from_mass_density`/`density_from_mass_radius` in `astrophysics/planetary.py`; `specific_gas_constant`/`sound_speed_ideal_gas` in `thermodynamics/laws.py` (differently parameterized from `mechanics/sound.py`'s `sound_speed_gas`); `SOLAR_ABSOLUTE_MAGNITUDE`/`ADIABATIC_INDEX_DIATOMIC` and the `STARCLASS` enum in `constants.py`; and `utils/units.py` plus the astronomy-scale entries in `utils/conversions.py`.

The submodule's own `pyproject.toml` declares `requires-python >=3.8` (the host app requires >=3.12), so code added there should avoid 3.9+ syntax — that's why `utils/units.py` uses plain `Enum` with `str` values rather than `StrEnum`, matching the `STARCLASS` convention already in `constants.py`.

Its formulas aren't always physically tight at the edges — `astrophysics.stellar.virial_temperature(mass, radius)` produces a wildly super-realistic temperature (and downstream luminosity/magnitude/habitable_zone) for the Sun's real mass and radius; that's the vendored formula's behavior, not a bug in the calling model. Likewise `oscillations/acoustics.py`'s `sound_speed_air` and `applications/environmental.py`'s same-named function use different formulas — a pre-existing inconsistency in the vendored library.

Because the submodule is a separate repo, changes there need their own commit/push (the README roadmap notes "also push naturedynamics when pushing worldcreator").

**`utils/logger.py`**: one shared app-wide `logger` (`logging.getLogger(__name__)`, i.e. always named `shamash.utils.logger` regardless of which module logs through it — intentional, not per-module) plus `configure_logging()` (stdout + optional file handler, formatter with `status_code`/`error_code`/`traceback` fields backfilled by a `_DefaultAppFields` filter so plain log calls don't `KeyError`). Two separate settings drive the file handler and shouldn't be conflated: `settings.log_file` is _where_ (a path that always has a value), `settings.log_to_file` is _whether_ (the boolean `-l` sets, and the one `configure_logging` gates on). `cli.main` assigns `log_to_file` before calling `configure_logging()`, so the flag has to be parsed first. New modules should log through `mk.logger` rather than calling `logging.getLogger(__name__)` themselves.

**`core/`**: `config.py` defines a `Settings` dataclass (module-level singleton `settings`) that loads `app_name`/`app_description`/version from `pyproject.toml` at runtime (`load_pyproject`, cached), plus logging settings (`log_level`, `log_file`, `log_to_file`) and a nested `Settings.Config` holding simulation defaults (`DEFAULT_MOON_ORBIT_SLOTS`, `DEFAULT_LAPLACE_RESONANCE_RATIO`, `DEFAULT_FIRST_MOON_ORBIT_RADIUS`). `exceptions/` defines a broad `AppError` hierarchy (config/DB/validation/auth/resource/business-logic/file/rate-limit) that logs on construction, plus an `ExceptionRegistry` and response-mapping helpers — mostly general-purpose scaffolding; prefer raising the most specific existing subclass over adding a new hierarchy.

**`services/`**: each service is a subpackage of the form `services/<name>/service.py`, re-exported from `services/__init__.py`:

- `services/base/` — `BaseService`, the thin CLI orchestration (resolve input path, load, initialize/export/print, return).
- `services/world/` — `Worldloader`, the YAML load/dump codec described above.
- `services/celestial/` — `CelestialService`: `kelvin_to_rgb` (color-temperature → RGB, ported from the `worldsmith.py` notebook — this is where that lives, not `utils/helpers.py`, which now holds `_to_plain`) and `planet_orbit_generator`/`star_orbit_generator`, which generate and `god.creates()` a resonance-spaced series of candidate `Orbit`s from `settings.Config`.

**Import conventions** — every first-party module imports the package exactly once, as `mk`, and reaches through it. There are no first-party `from ... import <symbol>` lines left in the package (the two deliberate exceptions are listed below):

```python
import shamash as mk

@dataclass(kw_only=True, repr=False)
class Star(mk.models.Object):
    mass: float = field(metadata={"si_unit": mk.utils.units.MassUnit.KG, ...})

    @property
    @mk.utils.PropertyMeta(si_unit=..., export_unit=...)
    def temperature(self) -> float:
        orbit = mk.god.summons(self.orbit)
```

| Spelling                             | Gives you                                                                                    |
| ------------------------------------ | -------------------------------------------------------------------------------------------- |
| `mk.god`, `mk.logger`, `mk.settings` | the three singletons, hoisted to the top level                                               |
| `mk.models.X`                        | `ENTITY_TYPES`, `Star`/`Planet`/`Moon`/`Orbit`, `Metaphysical`/`Physical`/`Object`/`Concept` |
| `mk.services.X`                      | `BaseService`, `Worldloader`, `CelestialService`                                             |
| `mk.core.exceptions.X`               | the whole `AppError` hierarchy                                                               |
| `mk.utils.X`                         | `PropertyMeta`, the metadata helpers, `AutoReprMixin`, `configure_logging`                   |
| `mk.utils.units.X`                   | every unit enum plus `convert`/`to_si`/`from_si`/`unit_from_symbol`                          |
| `mk.utils.<module>.X`                | anything not re-exported, e.g. `mk.utils.helpers._to_plain`                                  |

Two things stay on explicit `from ... import ...` lines, both for the same reason — attribute traversal only works on packages whose `__init__` imports their children:

- **`naturedynamics`.** Its `__init__.py` files are empty and its two outer levels have none at all (PEP 420 namespace packages), so `mk.naturedynamics....astrophysics.stellar` cannot resolve; keep `from shamash.naturedynamics.naturedynamics.astrophysics import stellar`.
- **`utils/units.py`**, itself a **pure re-export shim** for the submodule's `naturedynamics.naturedynamics.utils.units` (the doubled path is a mouthful in every model); add units in the submodule, never here.

Three rules keep this working — all three have already caused real breakage:

1. **Every re-exporting `__init__` is a lazy PEP 562 `__getattr__` map, not eager imports.** A leaf module's _class body_ asks for names through `mk.` — base classes, field metadata, decorators — while the package that owns that leaf is still importing; eager `from .stellar.star import Star` lines in `models/__init__.py` would hand those class bodies a half-initialised package. Each `__init__` therefore only defines a `name -> (module, attribute)` table and resolves on first access. Add a new export to **both** `_EXPORTS` and the `if TYPE_CHECKING:` block below it — type checkers can't see `__getattr__` exports, and pyright is otherwise blind to the whole model layer.
2. **The two names shadowed by same-named modules — `god` and `logger` — are bound eagerly, last, in `models/__init__.py` and `utils/__init__.py`.** Importing `shamash.models.god` makes the import machinery bind that _module_ as the package's `god` attribute, and a present attribute means `__getattr__` never fires: a lazy entry would hand back the module and `god.creates()` would fail with `AttributeError`, not `ImportError`, far from the cause. This bit again during the `mk` conversion. An eager binding wins the name back for good, because the machinery sets a parent attribute only on a submodule's _first_ load. Neither `models/god.py` nor `utils/logger.py` imports anything that reaches back, so the eager import costs no cycle. Spell them `mk.god` / `mk.logger`, and don't import either module by path.
3. **No model may touch `mk.services...` at module level** — only inside the function that uses it, as `orbit.orbital_distance_unit` does for `mk.services.CelestialService`. The laziness above makes attribute access defer, so this is far less sharp than it was (a stray module-level `from ...services.celestial.service import CelestialService` in `star.py` used to close the cycle `models → star → services.celestial → models`), but the rule stands: module-level attribute access still resolves at import time.

After changing imports, check every module still loads from a cold start, not just that the app runs — the app happens to import in an order that hides cycles:

```bash
for m in $(find src/shamash -name '*.py' -not -path '*/naturedynamics/*' -not -name '__main__.py' \
  | sed 's|^src/||; s|\.py$||; s|/|.|g; s|\.__init__$||' | sort -u); do
  venv/bin/python -c "import $m" >/dev/null 2>&1 || echo "FAIL $m"
done
```

**`gui/`**: empty stub (`main.py`, `__init__.py` both empty) — no GUI yet.

**`notebooks/`**: `marimo` notebooks (`orbital_mechanics.py`, `worldsmith.py`, `atm.py`) used to prototype physics/visualization before porting into `src/`. They need the `notebooks` extra plus `scipy`/`numpy`. `omniastro` provides `Body`/`Orbit`/`AtmosphereComposition`, distinct from the vendored `naturedynamics`. Run with `venv/bin/marimo edit notebooks/<file>.py` (the Makefile has a commented-out `notebook` target as a hint).
