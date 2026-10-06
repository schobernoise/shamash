"""The FastAPI application: wiring, not behaviour.

`create_app()` assembles the app so a test can build an isolated one, and
the module-level `app` is what `uvicorn shamash_server.app:app` imports.

Two things here are less obvious than they look.

**Error handlers, not try/except in routes.** Every failure — ours,
FastAPI's own validation, and an unrouted URL — is rendered through one
body shape by `errors`, so a client parses one thing. A handler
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
from pathlib import Path
from typing import Sequence

import shamash as sh
import shamash_server as srv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException


def _respond(request: Request, status: int, body: dict) -> Response:
    """Render an error body in whatever notation the client asked for."""
    media_type = srv.payload.media_type_out(request.headers.get("accept"))
    return Response(
        content=srv.payload.render(body, media_type),
        media_type=media_type,
        status_code=status,
    )


def _handle_app_error(request: Request, exc: Exception) -> Response:
    """Every AppError, mapped through the table in `errors`.

    The exception already logged itself when it was constructed — at DEBUG
    for the ones that are normal control flow — so nothing is logged again
    here.
    """
    status, body = srv.error_response(exc)
    return _respond(request, status, body)


def _handle_validation_error(request: Request, exc: Exception) -> Response:
    """FastAPI's own request validation, in our error shape.

    Its default body is `{"detail": [...]}`, which would be the one
    response a client has to parse differently from every other. The
    original report is kept under `details.fields`.
    """
    status, body = 422, srv.error_body(exc, 422)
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
    body = srv.error_body(exc, status)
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

    `exc_info=exc` explicitly, not `logger.exception`: a sync handler is run
    through a threadpool, where `sys.exc_info()` is empty, so `exception()`
    wrote a literal "NoneType: None" where the traceback should be. Every
    500 was therefore undiagnosable — the one thing this function exists to
    prevent.
    """
    sh.logger.error(
        "Unhandled %s on %s",
        type(exc).__name__,
        request.url.path,
        exc_info=exc,
    )
    return _respond(request, 500, srv.error_body(exc, 500))


def create_app() -> FastAPI:
    """Build the application. Called once at import; a test may call it again."""
    sh.utils.configure_logging()

    app = FastAPI(
        title=srv.config.DISTRIBUTION,
        description="The shamash-core engine over HTTP: world in, computed world out.",
        version=srv.settings.version,
    )

    # Registration order is load-bearing, and backwards from how it reads:
    # `add_middleware` inserts at the front of the stack, so the middleware
    # added *last* ends up outermost. CORS must therefore be added after
    # this one in order to wrap it.
    #
    # It has to wrap it because an `Exception` handler is installed in
    # Starlette's ServerErrorMiddleware, which sits outside the whole user
    # stack, CORS included — so a 500 came back with no
    # Access-Control-Allow-Origin, and the browser frontend this layer
    # formats errors for could not read the body of precisely the failures
    # it most needed to see. Catching inside the stack puts the response
    # back where the CORS middleware can add its headers. The handler stays
    # registered below as a last resort, for an exception raised in the
    # middleware chain itself.
    @app.middleware("http")
    async def catch_unexpected(request: Request, call_next):
        try:
            return await call_next(request)
        except Exception as exc:  # noqa: BLE001 — deliberate catch-all
            if isinstance(exc, sh.core.exceptions.AppError):
                return _handle_app_error(request, exc)
            return _handle_unexpected(request, exc)

    # Credentials stay off: the API is stateless and has no session
    # to protect, and allow_credentials with a broad origin list is how CORS
    # is usually got wrong.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=srv.settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    app.add_exception_handler(sh.core.exceptions.AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(Exception, _handle_unexpected)

    app.include_router(srv.routes.router)
    # The property doc pages ship inside shamash-core, so these are always
    # the pages for the engine version this server runs. Under /v1/ so the
    # frontend's existing proxy rules cover them with no new entry.
    app.mount(
        "/v1/docs/properties",
        StaticFiles(directory=Path(sh.__file__).parent / "docs" / "properties"),
        name="property-docs",
    )
    return app


app = create_app()


def serve(argv: Sequence[str] | None = None) -> int:
    """Run the app under uvicorn — the `shamash-server` console script.

    Flags override `srv.settings`, which reads SHAMASH_API_HOST/PORT from the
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

    parser = argparse.ArgumentParser(prog=srv.config.DISTRIBUTION)
    parser.add_argument("--host", default=srv.settings.host)
    parser.add_argument("--port", type=int, default=srv.settings.port)
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Restart on source changes (development only).",
    )
    args = parser.parse_args(argv)

    uvicorn.run(
        "shamash_server.app:app" if args.reload else app,
        host=args.host,
        port=args.port,
        reload=args.reload,
        access_log=False,
    )
    return 0
