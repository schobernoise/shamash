from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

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

    # Core
    app_name: str = self.get_project_config()["name"]
    app_description: str = self.get_project_config()["description"]
    debug: bool = False

    # Logging
    log_level: str = "INFO"
    log_file: Optional[str] = None

       case_sensitive = False

    def get_version(self) -> str:
        return load_pyproject().get("project", {}).get("version", "0.0.0")

    def get_project_config(self) -> Dict[str, Any]:
        return load_pyproject().get("project", {})

    def get_tool_config(self, tool_name: str) -> Dict[str, Any]:
        return load_pyproject().get("tool", {}).get(tool_name, {})

    @dataclass
    class Config:
        pass


settings = Settings()
