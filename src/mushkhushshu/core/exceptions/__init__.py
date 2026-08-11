"""Re-exports for the exception hierarchy.

    import mushkhushshu as mk

    raise mk.core.exceptions.EntityDoesNotExistError()

Prefer raising the most specific existing subclass over adding a new
hierarchy; when you do add one, export it here too — in both `_EXPORTS` and
the TYPE_CHECKING block.

Resolution is lazy (PEP 562 `__getattr__`) — see `mushkhushshu/__init__.py`
for why.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_APPERROR = "mushkhushshu.core.exceptions.apperror"
_SPACETIMEERROR = "mushkhushshu.core.exceptions.spacetimeerror"

_EXPORTS = {
    "AppError": _APPERROR,
    "ConfigurationError": _APPERROR,
    "EnvironmentVariableError": _APPERROR,
    "FileError": _APPERROR,
    "FileNotFoundError": _APPERROR,
    "FilePermissionError": _APPERROR,
    "EntityDoesNotExistError": _SPACETIMEERROR,
    "MissingRequiredFieldError": _SPACETIMEERROR,
    "NoOrbitRelationError": _SPACETIMEERROR,
}


def __getattr__(name: str):
    """Import an exception class on first access."""
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(_EXPORTS[name]), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:  # type checkers can't see __getattr__ exports
    from mushkhushshu.core.exceptions.apperror import (
        AppError,
        ConfigurationError,
        EnvironmentVariableError,
        FileError,
        FileNotFoundError,
        FilePermissionError,
    )
    from mushkhushshu.core.exceptions.spacetimeerror import (
        EntityDoesNotExistError,
        MissingRequiredFieldError,
        NoOrbitRelationError,
    )

__all__ = [
    "AppError",
    "ConfigurationError",
    "EnvironmentVariableError",
    "FileError",
    "FileNotFoundError",
    "FilePermissionError",
    "EntityDoesNotExistError",
    "MissingRequiredFieldError",
    "NoOrbitRelationError",
]
