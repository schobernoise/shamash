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
    "SampleDataError": _APPERROR,
    "InvalidWorldDataError": _CALCULATIONERROR,
    "MalformedWorldError": _CALCULATIONERROR,
    "UnknownEntityTypeError": _CALCULATIONERROR,
    "InvalidUnitError": _CALCULATIONERROR,
    "InvalidValueError": _CALCULATIONERROR,
    "InvalidChoiceError": _CALCULATIONERROR,
    "ValueOutOfRangeError": _CALCULATIONERROR,
    "TargetUnreachableError": _CALCULATIONERROR,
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
    "EntityHasDependentsError": _SPACETIMEERROR,
    "OrbitCollisionError": _SPACETIMEERROR,
    "NoSurfaceError": _SPACETIMEERROR,
    "InvalidProjectionError": _SPACETIMEERROR,
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(_EXPORTS[name]), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))


if TYPE_CHECKING:
    from shamash.core.exceptions.apperror import (
        AppError,
        ConfigurationError,
        InvalidConfigError,
        EnvironmentVariableError,
        FileError,
        FilePermissionError,
        MapProjectError,
        PlateDrawingError,
        SampleDataError,
        WorldFileNotFoundError,
    )
    from shamash.core.exceptions.calculationerror import (
        InvalidUnitError,
        TargetUnreachableError,
        InvalidValueError,
        InvalidChoiceError,
        ValueOutOfRangeError,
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
        EntityHasDependentsError,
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
    "SampleDataError",
    "InvalidWorldDataError",
    "MalformedWorldError",
    "UnknownEntityTypeError",
    "InvalidUnitError",
    "TargetUnreachableError",
    "InvalidValueError",
    "InvalidChoiceError",
    "ValueOutOfRangeError",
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
    "EntityHasDependentsError",
    "OrbitCollisionError",
    "NoSurfaceError",
    "InvalidProjectionError",
]
