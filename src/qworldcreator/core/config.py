from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    import tomli as tomllib


@lru_cache(maxsize=1)
def load_pyproject() -> Dict[str, Any]:
    """Load and cache pyproject.toml."""
    root = Path(__file__).resolve().parents[3]
    with (root / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)


@dataclass
class Settings:
    """This class contains development relevant settings"""

    debug: bool = False
    log_level: str = "DEBUG"
    log_file: str = "qworldcreator.log"
    log_to_file: bool = False
    app_name: str = field(init=False)
    app_description: str = field(init=False)
    error_trace_level = 10

    def __post_init__(self):
        config = self.get_project_config()
        self.app_name = config["name"]
        self.app_description = config["description"]

    def get_version(self) -> str:
        return load_pyproject().get("project", {}).get("version", "0.0.0")

    def get_project_config(self) -> Dict[str, Any]:
        return load_pyproject().get("project", {})

    def get_tool_config(self, tool_name: str) -> Dict[str, Any]:
        return load_pyproject().get("tool", {}).get(tool_name, {})

    @dataclass
    class Config:
        DEFAULT_MOON_ORBIT_SLOTS: int = 4
        DEFAULT_LAPLACE_RESONANCE_RATIO: float = 2.0
        DEFAULT_FIRST_MOON_ORBIT_RADIUS: float = 5.0


settings = Settings()
