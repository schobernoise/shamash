"""Re-exports for the exception hierarchy.

    import shamash as sh

    raise sh.core.exceptions.EntityDoesNotExistError()

Prefer raising the most specific existing subclass over adding a new
hierarchy; when you do add one, export it here too — in both `_EXPORTS` and
the TYPE_CHECKING block.

Resolution is lazy (PEP 562 `__getattr__`) — see `shamash/__init__.py`
for why.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

_APPERROR = "shamash.core.exceptions.apperror"
_CALCULATIONERROR = "shamash.core.exceptions.calculationerror"
_SPACETIMEERROR = "shamash.core.exceptions.spacetimeerror"

_EXPORTS = {
    "AppError": _APPERROR,
    "ConfigurationError": _APPERROR,
    "InvalidConfigError": _APPERROR,
    "EnvironmentVariableError": _APPERROR,
    "FileError": _APPERROR,
    "WorldFileNotFoundError": _APPERROR,
    "FilePermissionError": _APPERROR,
    "MapProjectError": _APPERROR,
    "PlateDrawingError": _APPERROR,
    "InvalidWorldDataError": _CALCULATIONERROR,
    "MalformedWorldError": _CALCULATIONERROR,
    "UnknownEntityTypeError": _CALCULATIONERROR,
    "InvalidUnitError": _CALCULATIONERROR,
    "InvalidValueError": _CALCULATIONERROR,
    "EntityDoesNotExistError": _SPACETIMEERROR,
    "MissingRequiredFieldError": _SPACETIMEERROR,
    "NoOrbitRelationError": _SPACETIMEERROR,
    "UnknownSpeciesError": _SPACETIMEERROR,
    "MissingModelDataError": _SPACETIMEERROR,
    "AdditionalInputRequiredError": _SPACETIMEERROR,
    "EntityAlreadyExistsError": _SPACETIMEERROR,
    "InvalidAnswerError": _SPACETIMEERROR,
    "InvalidParentError": _SPACETIMEERROR,
    "UnknownFieldError": _SPACETIMEERROR,
    "OrbitCollisionError": _SPACETIMEERROR,
    "NoSurfaceError": _SPACETIMEERROR,
    "InvalidProjectionError": _SPACETIMEERROR,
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
    from shamash.core.exceptions.apperror import (
        AppError,
        ConfigurationError,
        InvalidConfigError,
        EnvironmentVariableError,
        FileError,
        FilePermissionError,
        MapProjectError,
        PlateDrawingError,
        WorldFileNotFoundError,
    )
    from shamash.core.exceptions.calculationerror import (
        InvalidUnitError,
        InvalidValueError,
        InvalidWorldDataError,
        MalformedWorldError,
        UnknownEntityTypeError,
    )
    from shamash.core.exceptions.spacetimeerror import (
        EntityDoesNotExistError,
        MissingRequiredFieldError,
        NoOrbitRelationError,
        UnknownSpeciesError,
        MissingModelDataError,
        AdditionalInputRequiredError,
        EntityAlreadyExistsError,
        InvalidAnswerError,
        InvalidParentError,
        UnknownFieldError,
        OrbitCollisionError,
        NoSurfaceError,
        InvalidProjectionError,
    )

__all__ = [
    "AppError",
    "ConfigurationError",
    "InvalidConfigError",
    "EnvironmentVariableError",
    "FileError",
    "WorldFileNotFoundError",
    "FilePermissionError",
    "MapProjectError",
    "PlateDrawingError",
    "InvalidWorldDataError",
    "MalformedWorldError",
    "UnknownEntityTypeError",
    "InvalidUnitError",
    "InvalidValueError",
    "EntityDoesNotExistError",
    "MissingRequiredFieldError",
    "NoOrbitRelationError",
    "UnknownSpeciesError",
    "MissingModelDataError",
    "AdditionalInputRequiredError",
    "EntityAlreadyExistsError",
    "InvalidAnswerError",
    "InvalidParentError",
    "UnknownFieldError",
    "OrbitCollisionError",
    "NoSurfaceError",
    "InvalidProjectionError",
]
