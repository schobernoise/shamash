import dataclasses
import os
from dataclasses import dataclass, field

import yaml

import shamash as sh

from shamash.__version__ import project_metadata


def _load_config(path: str) -> "Settings.Config":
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
    debug: bool = False
    log_level: str = field(
        default_factory=lambda: os.getenv("SHAMASH_LOG_LEVEL", "DEBUG")
    )
    log_file: str = "shamash.log"
    log_to_file: bool = False
    app_name: str = field(init=False)
    app_description: str = field(init=False)
    error_trace_level = 10

    config_path: str = field(
        default_factory=lambda: os.getenv("SHAMASH_CONFIG_PATH", "config.yml")
    )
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
        keep_removed_snapshots: int = field(
            default=0,
            metadata={
                "description": "What removing a snapshot does with its plates "
                "and its builds: 0 deletes them, 1 keeps them beside the "
                "project as <name>.removed.",
                "choices": ((0, "delete"), (1, "keep as .removed")),
            },
        )
        preview_resolution: float = field(
            default=2.0,
            metadata={
                "description": "The grid spacing in degrees of every preview "
                "of Tectonics, Terrain and Climate, at the present and at a "
                "moment; it must divide 180 into whole cells.",
                "minimum": 0.5,
                "maximum": 10.0,
            },
        )


settings = Settings()
