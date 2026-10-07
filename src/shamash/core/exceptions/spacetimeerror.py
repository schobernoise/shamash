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


class AdditionalInputRequiredError(sh.core.exceptions.AppError):
    """Raised when a service cannot proceed without an answer from the user.

    The generalization of OrbitCollisionError below, which was the first
    of these: some choices have no safe default, and guessing one silently
    overwrites or silently duplicates. The questions travel in
    `details["questions"]` in the shape InteractionService.ask consumes, so
    a caller that *can* ask -- the CLI -- catches this, asks, and retries,
    while a caller that cannot -- an HTTP request, a piped run -- reports
    it as a 422 naming exactly what it would have needed.

    Being the base class is the point: a CLI catch of this one handles
    every question any service will ever raise, and shamash-server maps the
    whole branch to 422 down the MRO with a single entry.
    """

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
            # The question text, not just the field name: this message is
            # the whole report a piped run or an HTTP caller gets, and
            # "more input is required: conflict" names nothing they can act
            # on.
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
            # DEBUG, like MissingModelDataError: a caller that can ask
            # provokes this as control flow -- every interactive orbit
            # collision would otherwise log an ERROR for a question that was
            # answered a moment later. When nobody can answer, the failure is
            # reported by whoever could not: the CLI's EXIT FAILED with the
            # traceback, or a 422 body.
            log_level=log_level,
        )


class InvalidParentError(sh.core.exceptions.AppError):
    """Raised when an entity is asked to hang off a parent that cannot host it.

    The message is built here rather than stored anywhere, from what the
    child's field says it needs (`parent_needs`) and which types actually
    provide it. Nothing names a type, so this text follows the models: add
    surface_temperature to Moon and the sentence refusing a moon
    atmosphere stops being produced at all, with no edit to this class.
    """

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
        # Which strategies are offered depends on how many orbits exist:
        # reuse_first only makes sense for one, regenerate only for several.
        # shamash-web derives the same two menus from the same number
        # (CreateOrbitDialog.tsx); this puts the derivation on the server so
        # both clients read it off the error rather than each hardcoding it.
        if len(existing_orbit_ids) == 1:
            options = {
                "add": "keep it and add the new orbit alongside",
                "reuse_first": "wipe it and recreate it as the first orbit",
            }
        else:
            options = {
                "add": "add the new orbit alongside the existing ones",
                "regenerate": "respace the existing orbits, reusing their ids",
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
    """Raised when an answer given up front is not one of the offered options.

    A pre-seeded answer skips the menu that would have validated it, so
    `--answer strategy=bogus` would otherwise travel into the service and
    die as a bare ValueError about a strategy the caller never saw listed.
    """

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
    """Raised when a value is offered for a field the type does not have.

    The loader ignores unrecognised keys on purpose -- that is what lets a
    full export, computed properties and all, re-load. A value typed at the
    CLI is the opposite case: `--set masss=5` is a typo, and dropping it
    silently would create the entity with a default nobody chose.
    """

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
    """Raised when creating an entity would silently replace one.

    `god.creates` writes straight into the registry, so a reused id
    destroys whatever held it without a word. Two cases reach here: an id
    that is already taken, and a companion the user chose not to replace.
    """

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


class NoSurfaceError(sh.core.exceptions.AppError):
    """Raised when something needs a body's surface and the entity has none.

    "Has a surface" means "provides radius", asked of the class the same way
    `check_parent` asks, so the list of types that do qualify is assembled
    by the caller from the models rather than kept here.
    """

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
    """Raised when a CRS is asked for in a projection that cannot be given.

    Either the name is not one of the projections on offer, or the
    projection cannot take the central meridian it was given. Both are the
    caller's choice, which is why this is typed: a bare ValueError reached
    an HTTP caller as a 500.
    """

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
