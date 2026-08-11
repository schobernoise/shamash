import mushkhushshu as mk
from typing import Any, Dict, Optional, Union


class NoOrbitRelationError(mk.core.exceptions.AppError):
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
            status_code=mk.utils.enums.ErrorCategory.SPACE_TIME + 1,
            details=details,
        )


class EntityDoesNotExistError(mk.core.exceptions.AppError):
    """Raised, when God tries to summon an Entity that does not exist."""

    def __init__(
        self,
        message: str = "God tried to summon an Entity that does not exist in this World.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="ENTITY_DOES_NOT_EXIST",
            status_code=mk.utils.enums.ErrorCategory.SPACE_TIME + 2,
            details=details,
        )


class MissingRequiredFieldError(mk.core.exceptions.AppError):
    """Raised when a world file omits fields an entity cannot exist without.

    Caught before the entity is constructed, so the failure names the
    entity and every missing field at once, rather than surfacing later
    as a division by zero or a failed summons.
    """

    def __init__(
        self,
        entity_type: str,
        entity_id: str,
        missing: list,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = "{} '{}' is missing required field(s): {}".format(
            entity_type, entity_id, ", ".join(missing)
        )
        super().__init__(
            message=message,
            error_code="MISSING_REQUIRED_FIELD",
            status_code=mk.utils.enums.ErrorCategory.SPACE_TIME + 3,
            details={
                "entity_type": entity_type,
                "entity_id": entity_id,
                "missing": missing,
                **(details or {}),
            },
        )
