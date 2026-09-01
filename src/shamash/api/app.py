"""The FastAPI application: wiring, not behaviour.

`create_app()` assembles the app so a test can build an isolated one, and
the module-level `app` is what `uvicorn shamash.api.app:app` imports.

Two things here are less obvious than they look.

**Error handlers, not try/except in routes.** Every failure — ours,
FastAPI's own validation, and an unrouted URL — is rendered through one
body shape by `api.errors`, so a client parses one thing. A handler
registered for `AppError` catches the whole hierarchy at once, which is why
the routes contain no error handling of their own.

**Logging is configured once, here.** `configure_logging()` calls
`logging.basicConfig(force=True)`, which tears down every existing handler
— including uvicorn's. Calling it per request would rebuild the logging
tree on every request and mangle uvicorn's access log through a formatter
expecting `status_code`/`error_code` fields it never sets, so `serve()`
runs uvicorn with `access_log=False` and this layer logs requests itself.
"""

from __future__ import annotations

import argparse
from typing import Sequence

import shamash as sh
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from starlette.exceptions import HTTPException as StarletteHTTPException


def _respond(request: Request, status: int, body: dict) -> Response:
    """Render an error body in whatever notation the client asked for."""
    media_type = sh.api.payload.media_type_out(request.headers.get("accept"))
    return Response(
        content=sh.api.payload.render(body, media_type),
        media_type=media_type,
        status_code=status,
    )


def _handle_app_error(request: Request, exc: Exception) -> Response:
    """Every AppError, mapped through the table in `api.errors`.

    The exception already logged itself when it was constructed — at DEBUG
    for the ones that are normal control flow — so nothing is logged again
    here.
    """
    status, body = sh.api.error_response(exc)
    return _respond(request, status, body)


def _handle_validation_error(request: Request, exc: Exception) -> Response:
    """FastAPI's own request validation, in our error shape.

    Its default body is `{"detail": [...]}`, which would be the one
    response a client has to parse differently from every other. The
    original report is kept under `details.fields`.
    """
    status, body = 422, sh.api.error_body(exc, 422)
    body["error"].update(
        {
            "message": "The request does not match the endpoint's schema.",
            "code": "REQUEST_VALIDATION_ERROR",
            "details": {"fields": exc.errors() if hasattr(exc, "errors") else []},
        }
    )
    return _respond(request, status, body)


def _handle_http_exception(request: Request, exc: Exception) -> Response:
    """404s and the like — Starlette's, rendered in our shape."""
    status = getattr(exc, "status_code", 500)
    body = sh.api.error_body(exc, status)
    body["error"].update(
        {
            "message": str(getattr(exc, "detail", "HTTP error")),
            "code": "HTTP_{}".format(status),
        }
    )
    return _respond(request, status, body)


def _handle_unexpected(request: Request, exc: Exception) -> Response:
    """Anything that is not an AppError got here unplanned.

    Logged in full, because nobody else has: unlike an AppError, it did not
    log itself on construction. The client gets a fixed body — the message
    could name a path or a chunk of somebody else's world.
    """
    sh.logger.exception("Unhandled %s on %s", type(exc).__name__, request.url.path)
    return _respond(request, 500, sh.api.error_body(exc, 500))


def create_app() -> FastAPI:
    """Build the application. Called once at import; a test may call it again."""
    sh.utils.configure_logging()

    app = FastAPI(
        title=sh.settings.app_name,
        description=sh.settings.app_description,
        version=sh.settings.get_version(),
    )

    # The frontend framework is undecided, so both dev servers are allowed by
    # default. Credentials stay off: the API is stateless and has no session
    # to protect, and allow_credentials with a broad origin list is how CORS
    # is usually got wrong.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=sh.settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    app.add_exception_handler(sh.core.exceptions.AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(Exception, _handle_unexpected)

    app.include_router(sh.api.routes.router)
    return app


app = create_app()


def serve(argv: Sequence[str] | None = None) -> int:
    """Run the app under uvicorn — the `shamash-api` console script.

    Flags override `Settings`, which reads SHAMASH_API_HOST/PORT from the
    environment, so a container needs no flags and a developer needs no
    environment.

    `access_log=False` because `configure_logging()` has already replaced
    the root handlers with a formatter uvicorn's access records do not
    fill in; request logging belongs to this layer instead.

    `--reload` has to hand uvicorn the *import string* rather than the app
    object: the reloader re-imports the module in a fresh process on every
    change, which it cannot do with an object it was handed. Passing the
    object with reload on is silently ignored, so nothing would reload and
    nothing would say why.
    """
    import uvicorn

    parser = argparse.ArgumentParser(prog="{}-api".format(sh.settings.app_name))
    parser.add_argument("--host", default=sh.settings.api_host)
    parser.add_argument("--port", type=int, default=sh.settings.api_port)
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Restart on source changes (development only).",
    )
    args = parser.parse_args(argv)

    uvicorn.run(
        "shamash.api.app:app" if args.reload else app,
        host=args.host,
        port=args.port,
        reload=args.reload,
        access_log=False,
    )
    return 0
