from __future__ import annotations

import logging
from typing import Any, Dict, Tuple

import shamash as sh

DEFAULT_STATUS = 500
STORAGE = sh.utils.enums.ErrorCategory.APPLICATION + 20
PROJECTS = sh.utils.enums.ErrorCategory.APPLICATION + 30


class UnsupportedMediaTypeError(sh.core.exceptions.AppError):
    def __init__(self, content_type: str, supported: list) -> None:
        super().__init__(
            message="Cannot decode '{}'. Send one of: {}.".format(
                content_type, ", ".join(sorted(supported))
            ),
            error_code="UNSUPPORTED_MEDIA_TYPE",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 6,
            details={"content_type": content_type, "supported": sorted(supported)},
        )


class WorldNotFoundError(sh.core.exceptions.AppError):
    def __init__(self, world_id: int, revision: int | None = None) -> None:
        subject = "World {}".format(world_id)
        if revision is not None:
            subject = "Revision {} of world {}".format(revision, world_id)
        super().__init__(
            message="{} does not exist.".format(subject),
            error_code="WORLD_NOT_FOUND",
            status_code=STORAGE,
            details={"world_id": world_id, "revision": revision},
            log_level=logging.DEBUG,
        )


class RevisionConflictError(sh.core.exceptions.AppError):
    def __init__(self, world_id: int, revision: int) -> None:
        super().__init__(
            message="Revision {} of world {} was saved by another request. "
            "Reload the world and save again.".format(revision, world_id),
            error_code="REVISION_CONFLICT",
            status_code=STORAGE + 1,
            details={"world_id": world_id, "revision": revision},
            log_level=logging.WARNING,
        )


class StorageDisabledError(sh.core.exceptions.AppError):
    def __init__(self) -> None:
        super().__init__(
            message="This server stores no worlds: SHAMASH_DATABASE_URL is not set.",
            error_code="STORAGE_DISABLED",
            status_code=STORAGE + 2,
            log_level=logging.WARNING,
        )


class StorageUnavailableError(sh.core.exceptions.AppError):
    def __init__(self) -> None:
        super().__init__(
            message="The world database cannot be reached.",
            error_code="STORAGE_UNAVAILABLE",
            status_code=STORAGE + 3,
        )


class ProjectsDisabledError(sh.core.exceptions.AppError):
    def __init__(self) -> None:
        super().__init__(
            message="This server opens no map projects: SHAMASH_PROJECT_ROOT is not set.",
            error_code="PROJECTS_DISABLED",
            status_code=PROJECTS,
            log_level=logging.WARNING,
        )


class ProjectNotOpenError(sh.core.exceptions.AppError):
    def __init__(self) -> None:
        super().__init__(
            message="This server has no project open: SHAMASH_PROJECT is not set.",
            error_code="PROJECT_NOT_OPEN",
            status_code=PROJECTS + 6,
            log_level=logging.WARNING,
        )


class ProjectNotEmptyError(sh.core.exceptions.AppError):
    def __init__(self, name: str) -> None:
        super().__init__(
            message="Project {!r} is not empty: a new world goes only into an "
            "empty folder.".format(name),
            error_code="PROJECT_NOT_EMPTY",
            status_code=PROJECTS + 7,
            details={"project": name},
            log_level=logging.DEBUG,
        )


class ProjectHasNoWorldError(sh.core.exceptions.AppError):
    def __init__(self, name: str) -> None:
        super().__init__(
            message="Project {!r} has no world.yml yet.".format(name),
            error_code="PROJECT_HAS_NO_WORLD",
            status_code=PROJECTS + 9,
            details={"project": name},
            log_level=logging.DEBUG,
        )


class WorldChangedError(sh.core.exceptions.AppError):
    def __init__(self, current: str) -> None:
        super().__init__(
            message="world.yml changed on disk since it was opened. Reload it, or "
            "save again with the current ETag to overwrite it.",
            error_code="WORLD_CHANGED",
            status_code=PROJECTS + 8,
            details={"etag": current},
            log_level=logging.WARNING,
        )


class ProjectNotFoundError(sh.core.exceptions.AppError):
    def __init__(self, name: str) -> None:
        super().__init__(
            message="No map project {!r} in the project root.".format(name),
            error_code="PROJECT_NOT_FOUND",
            status_code=PROJECTS + 1,
            details={"project": name},
            log_level=logging.DEBUG,
        )


class LayerNotFoundError(sh.core.exceptions.AppError):
    def __init__(self, project: str, body: str, layer: str, missing: str) -> None:
        kind = "layer" if missing == "layer" else "{} layer".format(missing)
        message = "Project {!r} has no {} {!r} on {!r}.".format(
            project, kind, layer, body
        )
        if missing == "body":
            message = "Project {!r} maps no body {!r}.".format(project, body)
        super().__init__(
            message=message,
            error_code="LAYER_NOT_FOUND",
            status_code=PROJECTS + 2,
            details={"project": project, "body": body, "layer": layer},
            log_level=logging.DEBUG,
        )


class PreconditionRequiredError(sh.core.exceptions.AppError):
    def __init__(self, layer: str) -> None:
        super().__init__(
            message="Writing {} needs an If-Match header holding the ETag it was "
            "read with.".format(layer),
            error_code="PRECONDITION_REQUIRED",
            status_code=PROJECTS + 3,
            details={"layer": layer},
            log_level=logging.DEBUG,
        )


class LayerChangedError(sh.core.exceptions.AppError):
    def __init__(self, layer: str, current: str) -> None:
        super().__init__(
            message="{} changed since it was read (QGIS or a job wrote it). Reload "
            "the layer and edit again.".format(layer),
            error_code="LAYER_CHANGED",
            status_code=PROJECTS + 4,
            details={"layer": layer, "etag": current},
            log_level=logging.WARNING,
        )


class FeatureRejectedError(sh.core.exceptions.AppError):
    def __init__(self, layer: str, reason: str) -> None:
        super().__init__(
            message=reason,
            error_code="FEATURE_REJECTED",
            status_code=PROJECTS + 5,
            details={"layer": layer},
            log_level=logging.DEBUG,
        )


_STATUS_BY_TYPE: Dict[type, int] = {
    sh.core.exceptions.InvalidWorldDataError: 422,
    sh.core.exceptions.MissingRequiredFieldError: 422,
    sh.core.exceptions.UnknownSpeciesError: 422,
    sh.core.exceptions.MissingModelDataError: 422,
    sh.core.exceptions.EntityDoesNotExistError: 422,
    sh.core.exceptions.NoOrbitRelationError: 422,
    sh.core.exceptions.AdditionalInputRequiredError: 422,
    sh.core.exceptions.InvalidParentError: 422,
    sh.core.exceptions.InvalidAnswerError: 422,
    sh.core.exceptions.UnknownFieldError: 422,
    sh.core.exceptions.EntityAlreadyExistsError: 422,
    sh.core.exceptions.EntityHasDependentsError: 422,
    sh.core.exceptions.InvalidConfigError: 422,
    sh.core.exceptions.NoSurfaceError: 422,
    sh.core.exceptions.InvalidProjectionError: 422,
    UnsupportedMediaTypeError: 415,
    WorldNotFoundError: 404,
    RevisionConflictError: 409,
    StorageDisabledError: 503,
    StorageUnavailableError: 503,
    ProjectsDisabledError: 503,
    ProjectNotFoundError: 404,
    ProjectNotOpenError: 503,
    ProjectNotEmptyError: 409,
    ProjectHasNoWorldError: 404,
    WorldChangedError: 412,
    LayerNotFoundError: 404,
    PreconditionRequiredError: 428,
    LayerChangedError: 412,
    FeatureRejectedError: 422,
    sh.core.exceptions.FileError: 500,
    sh.core.exceptions.ConfigurationError: 500,
    sh.core.exceptions.AppError: DEFAULT_STATUS,
}


def http_status_for(error: BaseException) -> int:
    for cls in type(error).__mro__:
        status = _STATUS_BY_TYPE.get(cls)
        if status is not None:
            return status
    return DEFAULT_STATUS


def error_body(error: BaseException, status: int | None = None) -> Dict[str, Any]:
    status = http_status_for(error) if status is None else status
    if not isinstance(error, sh.core.exceptions.AppError):
        return {
            "error": {
                "message": "Internal server error.",
                "code": "INTERNAL_ERROR",
                "category": int(sh.utils.enums.ErrorCategory.APPLICATION),
                "status": status,
                "details": {},
            }
        }
    payload = error.to_dict()
    return {
        "error": {
            "message": payload["error"],
            "code": payload["code"],
            "category": int(payload["status_code"]),
            "status": status,
            "details": payload["details"],
        }
    }


def error_response(error: BaseException) -> Tuple[int, Dict[str, Any]]:
    status = http_status_for(error)
    return status, error_body(error, status)
