from dataclasses import dataclass, field

# The one first-party import not spelled through `import shamash as sh`, and
# it has to be: `sh.__version__` is the version *string* that
# `shamash/__init__.py` binds, so the module of the same name is unreachable
# by attribute. Everything else in this file follows the usual convention.
from shamash.__version__ import project_metadata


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
