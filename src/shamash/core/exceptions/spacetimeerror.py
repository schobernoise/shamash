import logging

import shamash as sh
from typing import Any, Dict, Optional, Union


class NoOrbitRelationError(sh.core.exceptions.AppError):
    """Raised, when an Object's calculation is done with
    an unrelated Orbit.
    E.g. Mars calculates distance to the sun, by using Orbit of Earth to Moon.

    Logs at DEBUG: iter_computed_properties reaches every property on every
    entity, so asking a body about an orbit it has nothing to do with is a
    normal step of a normal export, not an incident.
    """

    def __init__(
        self,
        message: str = "Object does not relate to this Orbit error.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="NO_ORBIT_RELATION_ERROR",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 1,
            details=details,
            log_level=logging.DEBUG,
        )


class EntityDoesNotExistError(sh.core.exceptions.AppError):
    """Raised, when God tries to summon an Entity that does not exist."""

    def __init__(
        self,
        message: str = "God tried to summon an Entity that does not exist in this World.",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="ENTITY_DOES_NOT_EXIST",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 2,
            details=details,
        )


class MissingRequiredFieldError(sh.core.exceptions.AppError):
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
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 3,
            details={
                "entity_type": entity_type,
                "entity_id": entity_id,
                "missing": missing,
                **(details or {}),
            },
        )


class UnknownSpeciesError(sh.core.exceptions.AppError):
    """Raised when a composition names a species with no known molar mass.

    Composition keys are hand-written in world YAML, so a typo would
    otherwise surface as a bare KeyError deep inside a weighted sum. Names
    every unknown species at once and points at the table to extend.
    """

    def __init__(
        self,
        species: list,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = (
            "No molar mass known for species: {}. Add them to "
            "naturedynamics.constants.MOLAR_MASSES.".format(", ".join(species))
        )
        super().__init__(
            message=message,
            error_code="UNKNOWN_SPECIES",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 4,
            details={"species": species, **(details or {})},
        )


class OrbitCollisionError(sh.core.exceptions.AppError):
    """Raised when creating a single orbit finds the parent already occupied.

    `CelestialService.create_single_orbit` needs a caller-chosen strategy
    (add/reuse_first/regenerate) once a parent already has at least one
    orbit -- this is the "warning!" moment the README's collision spec
    describes. Without an explicit strategy there is no safe default: it
    would either silently overwrite an existing orbit or silently pile up
    duplicates, either of which is worse than asking.
    """

    def __init__(
        self,
        parent_id: str,
        existing_orbit_ids: list,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = (
            "'{}' already has {} orbit(s) ({}); a strategy is required to "
            "add another.".format(
                parent_id, len(existing_orbit_ids), ", ".join(existing_orbit_ids)
            )
        )
        super().__init__(
            message=message,
            error_code="ORBIT_COLLISION",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 6,
            details={
                "parent_id": parent_id,
                "existing_orbit_ids": existing_orbit_ids,
                **(details or {}),
            },
        )


class MissingModelDataError(sh.core.exceptions.AppError):
    """Raised when a property needs optional fields the entity doesn't carry.

    Some inputs are deliberately optional -- a planet with no modelled core
    is still a valid planet, a star with no wind data is still a valid star.
    The failure therefore surfaces at use, naming every missing field at
    once, rather than as a TypeError on None deep inside a calculation.

    Logs at DEBUG for the same reason: a world that declines to model a
    core raises this once per magnetic property on every dump, and none of
    those is an error the operator can act on.
    """

    def __init__(
        self,
        entity_id: str,
        missing: list,
        kind: str = "data",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = "'{}' is missing {} this world file does not provide: {}.".format(
            entity_id, kind, ", ".join(missing)
        )
        super().__init__(
            message=message,
            error_code="MISSING_MODEL_DATA",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 5,
            details={
                "entity_id": entity_id,
                "missing": missing,
                "kind": kind,
                **(details or {}),
            },
            log_level=logging.DEBUG,
        )
