from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

from .__version__ import __version__

__author__ = "Fabian Schober"

_SUBPACKAGES = frozenset({"cli", "core", "models", "services", "utils"})
_SINGLETONS = {
    "god": ("shamash.models", "god"),
    "logger": ("shamash.utils", "logger"),
    "settings": ("shamash.core.config", "settings"),
}


def __getattr__(name: str):
    if name in _SUBPACKAGES:
        value = importlib.import_module(f"{__name__}.{name}")
    elif name in _SINGLETONS:
        module_path, attribute = _SINGLETONS[name]
        value = getattr(importlib.import_module(module_path), attribute)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | _SUBPACKAGES | set(_SINGLETONS))


if TYPE_CHECKING:
    from shamash import cli, core, models, services, utils
    from shamash.core.config import settings
    from shamash.models.god import god
    from shamash.utils.logger import logger

__all__ = [
    "__version__",
    "__author__",
    "cli",
    "core",
    "god",
    "logger",
    "models",
    "services",
    "settings",
    "utils",
]
