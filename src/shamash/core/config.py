import os
from dataclasses import dataclass, field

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


def _env_origins() -> list[str]:
    """SHAMASH_CORS_ORIGINS as a list, or the dev servers if unset."""
    raw = os.getenv("SHAMASH_CORS_ORIGINS")
    if raw is None:
        return list(_DEV_ORIGINS)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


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
    api_port: int = field(
        default_factory=lambda: int(os.getenv("SHAMASH_API_PORT", "8000"))
    )
    #: Browser origins allowed to call the API. Defaults to the two dev
    #: servers the frontend might be served from — Vite's 5173 and Angular's
    #: 4200 — since the framework choice is still open. Comma-separated in
    #: SHAMASH_CORS_ORIGINS to override.
    cors_origins: list[str] = field(default_factory=lambda: _env_origins())

    def __post_init__(self):
        config = project_metadata()
        self.app_name = config["name"]
        self.app_description = config["description"]

    def get_version(self) -> str:
        return project_metadata()["version"]

    @dataclass
    class Config:
        DEFAULT_MOON_ORBIT_SLOTS: int = 4
        DEFAULT_LAPLACE_RESONANCE_RATIO: float = 2.0
        DEFAULT_FIRST_MOON_ORBIT_RADIUS: float = 5.0


settings = Settings()
