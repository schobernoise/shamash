import logging

import shamash as sh
from typing import Any, Dict, Optional, Union


class NoOrbitRelationError(sh.core.exceptions.AppError):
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


class AdditionalInputRequiredError(sh.core.exceptions.AppError):
    def __init__(
        self,
        questions: list,
        message: Optional[str] = None,
        error_code: str = "ADDITIONAL_INPUT_REQUIRED",
        status_code: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
        log_level: int = logging.DEBUG,
    ) -> None:
        if message is None:
            message = "More input is required. {}".format(
                " ".join("{} ({})".format(q["question"], q["name"]) for q in questions)
            )
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=(
                sh.utils.enums.ErrorCategory.SPACE_TIME + 7
                if status_code is None
                else status_code
            ),
            details={"questions": questions, **(details or {})},
            log_level=log_level,
        )


class InvalidParentError(sh.core.exceptions.AppError):
    def __init__(
        self,
        child_type: str,
        field_name: str,
        parent_id: str,
        parent_type: str,
        missing: list,
        legal_types: list,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        article = "an" if parent_type[:1] in "AEIOU" else "a"
        message = (
            "{} cannot hang off '{}': {} {} has no {}, which {}.{} needs. "
            "Types that do: {}.".format(
                child_type,
                parent_id,
                article,
                parent_type,
                ", ".join(missing),
                child_type,
                field_name,
                ", ".join(legal_types) or "none",
            )
        )
        super().__init__(
            message=message,
            error_code="INVALID_PARENT",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 8,
            details={
                "child_type": child_type,
                "field": field_name,
                "parent_id": parent_id,
                "parent_type": parent_type,
                "missing": missing,
                "legal_parent_types": legal_types,
                **(details or {}),
            },
        )


class OrbitCollisionError(AdditionalInputRequiredError):
    def __init__(
        self,
        parent_id: str,
        existing_orbit_ids: list,
        details: Optional[Dict[str, Any]] = None,
        users: Optional[Dict[str, list]] = None,
    ) -> None:
        named = ", ".join(
            "{} ({})".format(orbit_id, ", ".join(users[orbit_id]))
            if users and users.get(orbit_id)
            else orbit_id
            for orbit_id in existing_orbit_ids
        )
        message = "'{}' already has {} orbit(s): {}. How should the new orbit fit in?".format(
            parent_id, len(existing_orbit_ids), named
        )
        first = existing_orbit_ids[0]
        if len(existing_orbit_ids) == 1:
            options = {
                "add": "keep {} and add the new orbit alongside".format(first),
                "reuse_first": "move {} to the new values and put the new body on it too".format(first),
            }
        else:
            options = {
                "add": "add the new orbit alongside the existing ones",
                "regenerate": "respace the existing orbits outwards from the new distance, reusing their ids, and put the new body on {}".format(first),
            }
        super().__init__(
            questions=[{"name": "strategy", "question": message, "options": options}],
            message=message,
            error_code="ORBIT_COLLISION",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 6,
            details={
                "parent_id": parent_id,
                "existing_orbit_ids": existing_orbit_ids,
                **(details or {}),
            },
        )


class InvalidAnswerError(sh.core.exceptions.AppError):
    def __init__(
        self,
        name: str,
        answer,
        options: list,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = "'{}' is not a valid answer for '{}'. Options: {}.".format(
            answer, name, ", ".join(options)
        )
        super().__init__(
            message=message,
            error_code="INVALID_ANSWER",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 10,
            details={
                "question": name,
                "answer": answer,
                "options": options,
                **(details or {}),
            },
        )


class UnknownFieldError(sh.core.exceptions.AppError):
    def __init__(
        self,
        entity_type: str,
        unknown: list,
        known: list,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = "{} has no field(s): {}. Settable fields: {}.".format(
            entity_type, ", ".join(unknown), ", ".join(known)
        )
        super().__init__(
            message=message,
            error_code="UNKNOWN_FIELD",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 11,
            details={
                "entity_type": entity_type,
                "unknown": unknown,
                "known": known,
                **(details or {}),
            },
        )


class EntityAlreadyExistsError(sh.core.exceptions.AppError):
    def __init__(
        self,
        entity_id: str,
        entity_type: str,
        parent_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = "{} '{}' already exists{}.".format(
            entity_type, entity_id, " on '{}'".format(parent_id) if parent_id else ""
        )
        super().__init__(
            message=message,
            error_code="ENTITY_ALREADY_EXISTS",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 9,
            details={
                "entity_id": entity_id,
                "entity_type": entity_type,
                "parent_id": parent_id,
                **(details or {}),
            },
        )


class MissingModelDataError(sh.core.exceptions.AppError):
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


class NoSurfaceError(sh.core.exceptions.AppError):
    def __init__(
        self,
        entity_id: str,
        entity_type: str,
        purpose: str,
        surface_types: list,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = (
            "{} '{}' has no radius, so there is no surface to {}. "
            "Types that do: {}.".format(
                entity_type, entity_id, purpose, ", ".join(surface_types) or "none"
            )
        )
        super().__init__(
            message=message,
            error_code="NO_SURFACE",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 12,
            details={
                "entity_id": entity_id,
                "entity_type": entity_type,
                "surface_types": surface_types,
                **(details or {}),
            },
        )


class InvalidProjectionError(sh.core.exceptions.AppError):
    def __init__(
        self,
        message: str,
        projection: str,
        central_meridian: float,
        projections: tuple,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="INVALID_PROJECTION",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 13,
            details={
                "projection": projection,
                "central_meridian": central_meridian,
                "projections": list(projections),
                **(details or {}),
            },
        )


class EntityHasDependentsError(sh.core.exceptions.AppError):
    def __init__(
        self,
        entity_id: str,
        dependents: list,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = "'{}' is the parent of {}; delete those first, or delete with --cascade.".format(
            entity_id, ", ".join(dependents)
        )
        super().__init__(
            message=message,
            error_code="ENTITY_HAS_DEPENDENTS",
            status_code=sh.utils.enums.ErrorCategory.SPACE_TIME + 14,
            details={
                "entity_id": entity_id,
                "dependents": dependents,
                **(details or {}),
            },
        )
