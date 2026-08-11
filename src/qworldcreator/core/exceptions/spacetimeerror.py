from qworldcreator.core.exceptions.apperror import AppError
from qworldcreator.utils.enums import ErrorCategory
from typing import Any, Dict, Optional, Union


class NoOrbitRelationError(AppError):
    """Raised, when an Object's calculation is done with
    an unrelated Orbit.
    E.g. Mars calculates distance to the sun, by using Orbit of Earth to Moon."""

    def __init__(
        self,
        message: str = "Object does not relate to this Orbit error.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="NO_ORBIT_RELATION_ERROR",
            status_code=ErrorCategory.SPACE_TIME + 1,
            details=details,
        )


class EntityDoesNotExistError(AppError):
    """Raised, when God tries to summon an Entity that does not exist."""

    def __init__(
        self,
        message: str = "God tried to summon an Entity that does not exist in this World.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="ENTITY_DOES_NOT_EXIST",
            status_code=ErrorCategory.SPACE_TIME + 2,
            details=details,
        )
