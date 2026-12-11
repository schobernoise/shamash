from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Sequence

import shamash as sh
import shamash_server as srv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

FOLLOWERS_GRACE_SECONDS = 1


def _property_docs() -> Path:
    resolve = getattr(sh.utils.docs, "properties_directory", None)
    return resolve() if resolve else Path(sh.__file__).parent / "docs" / "properties"


def _respond(request: Request, status: int, body: dict) -> Response:
    media_type = srv.payload.media_type_out(request.headers.get("accept"))
    return Response(
        content=srv.payload.render(body, media_type),
        media_type=media_type,
        status_code=status,
    )


def _handle_app_error(request: Request, exc: Exception) -> Response:
    status, body = srv.error_response(exc)
    return _respond(request, status, body)


def _handle_validation_error(request: Request, exc: Exception) -> Response:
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
    sh.logger.error(
        "Unhandled %s on %s",
        type(exc).__name__,
        request.url.path,
        exc_info=exc,
    )
    return _respond(request, 500, srv.error_body(exc, 500))


@asynccontextmanager
async def _lifespan(app: FastAPI):
    if srv.settings.database_url:
        applied = srv.storage.migrate()
        sh.logger.info(
            "World database ready; migrations applied now: %s", applied or "none"
        )
    yield
    srv.previews.stop_all()
    srv.jobs.stop_all()


def create_app() -> FastAPI:
    sh.utils.configure_logging()

    app = FastAPI(
        title=srv.config.DISTRIBUTION,
        description="The shamash-core engine over HTTP: world in, computed world out.",
        version=srv.settings.version,
        docs_url="/v1/api-docs",
        redoc_url="/v1/redoc",
        lifespan=_lifespan,
    )

    @app.middleware("http")
    async def catch_unexpected(request: Request, call_next):
        try:
            return await call_next(request)
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, sh.core.exceptions.AppError):
                return _handle_app_error(request, exc)
            return _handle_unexpected(request, exc)

    app.add_exception_handler(sh.core.exceptions.AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(Exception, _handle_unexpected)

    app.include_router(srv.routes.router)
    app.mount(
        "/v1/docs/properties",
        StaticFiles(directory=_property_docs()),
        name="property-docs",
    )
    if srv.settings.web_root:
        _serve_web(app, Path(srv.settings.web_root).resolve())
    return app


class _Revalidated(StaticFiles):
    def lookup_path(self, path: str):
        found, stat = super().lookup_path(path)
        if stat is None and not path.endswith(".html"):
            return super().lookup_path(path + ".html")
        return found, stat

    async def get_response(self, path: str, scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


def _serve_web(app: FastAPI, root: Path) -> None:
    index = root / "index.html"
    if not index.is_file():
        raise FileNotFoundError(
            "SHAMASH_WEB_ROOT={} holds no index.html: build the web app "
            "(npm --prefix desktop run build) or unset it".format(root)
        )
    app.mount("/docs", _Revalidated(directory=root / "docs", html=True), name="web-docs")

    @app.get("/{path:path}", include_in_schema=False)
    async def web_app(path: str) -> Response:
        if path.startswith("v1/"):
            raise StarletteHTTPException(404)
        if path == "docs":
            return RedirectResponse("/docs/")
        file = (root / path).resolve()
        if file.is_file() and file.is_relative_to(root) and file != index:
            return FileResponse(file)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()


def serve(argv: Sequence[str] | None = None) -> int:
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
        timeout_graceful_shutdown=FOLLOWERS_GRACE_SECONDS,
    )
    return 0
