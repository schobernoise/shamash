"""Which HTTP status each application error deserves, and what the client sees.

`AppError.status_code` is **not** an HTTP status — it holds an
`ErrorCategory` value (1000 application / 2000 calculation / 3000 space-time),
used for log correlation. Repurposing it would break the log formatter and
force every existing raise site to think about HTTP. So the mapping lives
here, in the API layer, where HTTP is the subject.

The table is keyed by exception class and read **down the MRO**, so a new
subclass inherits its parent's status without anyone editing this file: every
`InvalidWorldDataError` is a 422 whether or not it is listed. Only add an
entry when a subclass genuinely deserves a *different* status from its base.

The dividing line is whose mistake it is. A world that parsed and then said
something the model cannot accept is the caller's — 422, with `code` carrying
the specifics. Everything else is ours — 500, with the message withheld.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

import shamash as sh

#: Fallback for anything not in the table, including plain builtins.
DEFAULT_STATUS = 500


class UnsupportedMediaTypeError(sh.core.exceptions.AppError):
    """Raised when a request body arrives as something we cannot decode.

    The one error class that lives in the API package rather than in
    `core/exceptions/`: a media type is meaningless outside HTTP, and
    nothing below this layer has any use for it. It still descends from
    `AppError` so it travels the same handler and renders the same body as
    everything else.
    """

    def __init__(self, content_type: str, supported: list) -> None:
        super().__init__(
            message="Cannot decode '{}'. Send one of: {}.".format(
                content_type, ", ".join(sorted(supported))
            ),
            error_code="UNSUPPORTED_MEDIA_TYPE",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 6,
            details={"content_type": content_type, "supported": sorted(supported)},
        )


_STATUS_BY_TYPE: Dict[type, int] = {
    # The submitted world is wrong. 422 rather than 400 throughout: the
    # payload itself parsed and is well-formed, so the complaint is about
    # what it *says*. `MalformedWorldError` and friends inherit this.
    sh.core.exceptions.InvalidWorldDataError: 422,
    sh.core.exceptions.MissingRequiredFieldError: 422,
    sh.core.exceptions.UnknownSpeciesError: 422,
    sh.core.exceptions.MissingModelDataError: 422,
    # Deliberately not 404. A dangling `parent_star` is a bad reference
    # *inside the submitted world*, not a URL that doesn't resolve — the
    # request found its handler perfectly well.
    sh.core.exceptions.EntityDoesNotExistError: 422,
    sh.core.exceptions.NoOrbitRelationError: 422,
    # Also about the submitted world's state: it already has orbit(s) for
    # this parent and the caller didn't say how to reconcile that.
    # OrbitCollisionError subclasses this, so it is covered by the MRO walk;
    # the entry is here for every other question a service learns to ask.
    sh.core.exceptions.AdditionalInputRequiredError: 422,
    # A parent that cannot host this child is a statement about the
    # submitted world, not about the request URL.
    sh.core.exceptions.InvalidParentError: 422,
    # An answer the caller supplied that was not on the menu.
    sh.core.exceptions.InvalidAnswerError: 422,
    # A field name the caller supplied that this type does not have.
    sh.core.exceptions.UnknownFieldError: 422,
    # The submitted world already holds this id; the caller picked it.
    sh.core.exceptions.EntityAlreadyExistsError: 422,
    # A PUT /v1/settings payload with a field out of range -- the caller's
    # mistake, not ConfigurationError's "our deployment is broken".
    sh.core.exceptions.InvalidConfigError: 422,
    # A CRS asked of an entity with no radius -- an Atmosphere, an Orbit.
    # A statement about the submitted world, like InvalidParentError.
    sh.core.exceptions.NoSurfaceError: 422,
    # A projection that does not exist, or a polar one given a central
    # meridian: the caller's choice of parameters.
    sh.core.exceptions.InvalidProjectionError: 422,
    # The one status that isn't 422 or 500: the body never got as far as
    # being a world, so there is nothing in it to complain about.
    UnsupportedMediaTypeError: 415,
    # Ours, all of them. The API takes no filesystem path from anybody, so a
    # file error means the deployment cannot read its own seed world; a 404
    # here would blame the caller for a broken install.
    sh.core.exceptions.FileError: 500,
    sh.core.exceptions.ConfigurationError: 500,
    sh.core.exceptions.AppError: DEFAULT_STATUS,
}


def http_status_for(error: BaseException) -> int:
    """The HTTP status for `error`, inherited from the nearest listed base."""
    for cls in type(error).__mro__:
        status = _STATUS_BY_TYPE.get(cls)
        if status is not None:
            return status
    return DEFAULT_STATUS


def error_body(error: BaseException, status: int | None = None) -> Dict[str, Any]:
    """The JSON body for `error`, as one `error` object.

    Built from `AppError.to_dict()` so there is a single account of what an
    application error exposes, with one rename: `to_dict`'s `status_code` key
    holds an `ErrorCategory`, and a key by that name sitting in an HTTP
    response would be read as the HTTP status by everyone who saw it. It
    arrives here as `category`, and `status` is the real one.

    Anything that is not an `AppError` reached the handler unplanned, so it
    gets a fixed body: its message may name a path, a query or a chunk of
    somebody else's world, none of which the caller is owed. The full
    exception is the handler's job to log.
    """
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
    """`(status, body)` for `error` — what a handler needs, in one call."""
    status = http_status_for(error)
    return status, error_body(error, status)
