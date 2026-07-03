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


class Settings:
    # Core
    app_name: str = "My Package"
    app_description: str = "My awesome package"
    environment: str = "development"
    debug: bool = False

    # Logging
    log_level: str = "INFO"
    log_file: Optional[str] = None

    # Database
    database_url: str = "sqlite:///./app.db"
    database_pool_size: int = 5

    # API
    cors_origins: tuple[str, ...] = ("*",)
    api_prefix: str = "/api/v1"

    # Services
    external_api_url: Optional[str] = None
    api_key: Optional[str] = None

    env_file = ".env"
    env_file_encoding = "utf-8"
    case_sensitive = False

    def get_version(self) -> str:
        return load_pyproject().get("project", {}).get("version", "0.0.0")

    def get_project_config(self) -> Dict[str, Any]:
        return load_pyproject().get("project", {})

    def get_tool_config(self, tool_name: str) -> Dict[str, Any]:
        return load_pyproject().get("tool", {}).get(tool_name, {})


settings = Settings()
