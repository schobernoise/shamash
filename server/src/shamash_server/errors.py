from __future__ import annotations

import logging
from typing import Any, Dict, Tuple

import shamash as sh

DEFAULT_STATUS = 500
STORAGE = sh.utils.enums.ErrorCategory.APPLICATION + 20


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
    sh.core.exceptions.InvalidConfigError: 422,
    sh.core.exceptions.NoSurfaceError: 422,
    sh.core.exceptions.InvalidProjectionError: 422,
    UnsupportedMediaTypeError: 415,
    WorldNotFoundError: 404,
    RevisionConflictError: 409,
    StorageDisabledError: 503,
    StorageUnavailableError: 503,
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
