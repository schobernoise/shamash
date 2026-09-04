import dataclasses
import os
from dataclasses import dataclass, field

import yaml

import shamash as sh

# The one first-party import not spelled through `import shamash as sh`, and
# it has to be: `sh.__version__` is the version *string* that
# `shamash/__init__.py` binds, so the module of the same name is unreachable
# by attribute. Everything else in this file follows the usual convention.
from shamash.__version__ import project_metadata

_DEV_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4200",
    "http://127.0.0.1:4200",
)


def _env_port(default: int = 8000) -> int:
    """SHAMASH_API_PORT as an int, falling back rather than raising.

    This runs in a `default_factory` on the module-level `settings`, i.e.
    the first time anything touches `sh.settings` -- which the CLI does
    immediately, before it has any opinion about HTTP. A bare `int()` there
    means `SHAMASH_API_PORT=` (docker-compose's usual spelling of "unset")
    kills `shamash -p` with a ValueError about a port it never wanted,
    undoing the "nothing raises on the way in" property `__version__.py`
    was rewritten to establish. Warn and carry on instead: the operator
    sees why the server is on the wrong port, and the CLI still runs.
    """
    raw = os.getenv("SHAMASH_API_PORT")
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        sh.logger.warning(
            "SHAMASH_API_PORT=%r is not a number; using %d.", raw, default
        )
        return default


def _env_origins() -> list[str]:
    """SHAMASH_CORS_ORIGINS as a list, or the dev servers if unset."""
    raw = os.getenv("SHAMASH_CORS_ORIGINS")
    if raw is None:
        return list(_DEV_ORIGINS)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def _load_config(path: str) -> "Settings.Config":
    """`Settings.Config` from `path`, or the dataclass defaults.

    Runs from `Settings.__post_init__`, so the same "nothing raises on the
    way in" rule `_env_port` established applies here too: a missing file
    (the common case -- nothing has ever been saved yet) or one that fails
    to parse both fall back to defaults rather than killing the process
    that was only trying to read its own settings.
    """
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
    except OSError:
        return Settings.Config()
    except yaml.YAMLError as error:
        sh.logger.warning("%s: could not be parsed as YAML (%s); using defaults.", path, error)
        return Settings.Config()

    if not isinstance(data, dict):
        sh.logger.warning("%s: does not contain a mapping; using defaults.", path)
        return Settings.Config()

    known = {f.name for f in dataclasses.fields(Settings.Config)}
    try:
        return Settings.Config(**{k: v for k, v in data.items() if k in known})
    except TypeError as error:
        sh.logger.warning("%s: %s; using defaults.", path, error)
        return Settings.Config()


@dataclass
class Settings:
    """This class contains development relevant settings"""

    debug: bool = False
    log_level: str = "DEBUG"
    log_file: str = "shamash.log"
    log_to_file: bool = False
    app_name: str = field(init=False)
    app_description: str = field(init=False)
    error_trace_level = 10

    # The HTTP layer. Read from the environment rather than a settings file:
    # there is no pydantic-settings or dotenv here, and a container sets
    # environment variables anyway. Host defaults to loopback, not 0.0.0.0 —
    # a deployment that wants to be reachable says so explicitly.
    api_host: str = field(
        default_factory=lambda: os.getenv("SHAMASH_API_HOST", "127.0.0.1")
    )
    api_port: int = field(default_factory=_env_port)
    #: Browser origins allowed to call the API. Defaults to the two dev
    #: servers the frontend might be served from. 5173 is Vite's, which is
    #: what `frontend/` uses; 4200 is Angular's, kept because it costs nothing
    #: and the choice was open when this was written. Development goes through
    #: Vite's proxy and never exercises CORS at all — this is for a deployed
    #: build. Comma-separated in SHAMASH_CORS_ORIGINS to override.
    cors_origins: list[str] = field(default_factory=lambda: _env_origins())
    #: Where the live-editable simulation settings persist. Same
    #: relative-to-cwd convention as `log_file` -- a container sets this
    #: explicitly, a developer doesn't have to. Absent by default: nothing
    #: is written here until the Settings page saves for the first time.
    config_path: str = field(
        default_factory=lambda: os.getenv("SHAMASH_CONFIG_PATH", "config.yml")
    )
    #: The live `Config` instance -- set in `__post_init__`, not a dataclass
    #: field, because it's derived from `config_path` rather than something
    #: a caller passes in.
    config: "Settings.Config" = field(init=False)

    def __post_init__(self):
        info = project_metadata()
        self.app_name = info["name"]
        self.app_description = info["description"]
        self.config = _load_config(self.config_path)

    def get_version(self) -> str:
        return project_metadata()["version"]

    @dataclass
    class Config:
        """Simulation defaults, editable at runtime via `PUT /v1/settings`.

        An instance now, not just a namespace of class attributes -- see
        `sh.settings.config`. Read these at the point of use, never as a
        function's default parameter value: a default is evaluated once at
        import time, so it would freeze whatever the value was then and
        silently ignore every later edit.
        """

        default_moon_orbit_slots: int = field(
            default=4,
            metadata={
                "description": "How many candidate moon-orbit slots "
                "planet_orbit_generator/star_orbit_generator create at once."
            },
        )
        default_laplace_resonance_ratio: float = field(
            default=2.0,
            metadata={
                "description": "Spacing multiplier applied to each "
                "successive generated orbit's semi_major_axis -- a "
                "Laplace/Bode's-Law-style resonance ratio. The original "
                "spreadsheet's equivalent modifier is 0.3 for our solar "
                "system; this app's default of 2.0 doubles each slot's "
                "radius instead of scaling it logarithmically.",
            },
        )
        default_first_moon_orbit_radius: float = field(
            default=5.0,
            metadata={
                "description": "semi_major_axis (m) of the first generated "
                "orbit slot, before the resonance ratio is applied to the "
                "rest.",
            },
        )


settings = Settings()
