"""Re-exports for the exception hierarchy.

    from qworldcreator.core.exceptions import EntityDoesNotExistError

Prefer raising the most specific existing subclass over adding a new
hierarchy; when you do add one, export it here too.
"""

from qworldcreator.core.exceptions.apperror import (
    AppError,
    ConfigurationError,
    EnvironmentVariableError,
    FileError,
    FileNotFoundError,
    FilePermissionError,
)
from qworldcreator.core.exceptions.spacetimeerror import (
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
