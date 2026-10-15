from typing import Any, Dict, Optional, List
import inspect
import logging

import shamash as sh


class AppError(Exception):
    """Base exception for all application-specific errors.

    All custom exceptions should inherit from this class to ensure
    consistent error handling across the application.

    Attributes:
        message: Human-readable error message
        error_code: Unique error code for categorizing errors
        status_code: An `ErrorCategory` value (1000 application / 2000
            calculation / 3000 space-time), *not* an HTTP status, despite
            the name. It is what the log formatter correlates on. The HTTP
            mapping lives in shamash-server's `errors.py`, keyed by exception class.
        details: Additional context about the error
    """

    def __init__(
        self,
        message: str = "An application error occurred",
        error_code: Optional[str] = None,
        status_code: int = sh.utils.enums.ErrorCategory.APPLICATION,
        details: Optional[Dict[str, Any]] = None,
        log_level: int = logging.ERROR,
    ) -> None:
        self.message = message
        self.error_code = error_code or self.__class__.__name__
        self.status_code = status_code
        self.details = details or {}
        self.stack_trace: List[str] = self._capture_stack_trace(
            sh.settings.error_trace_level
        )
        super().__init__(self.message)
        self._log(log_level)

    def to_dict(self) -> Dict[str, Any]:
        """The error as a mapping, for an API response body.

        shamash-server's `errors.error_body` is the caller, and it re-labels `status_code`
        to `category` on the way out: an HTTP response carrying a key of that
        name would have everyone reading it as the HTTP status.
        """
        return {
            "error": self.message,
            "code": self.error_code,
            "status_code": self.status_code,
            "details": self.details,
        }

    def __str__(self) -> str:
        return f"[{self.error_code}] {self.message}"

    def _capture_stack_trace(self, depth: int) -> List[str]:
        """Minimal call stack at the point this error was constructed,
        as a list of qualified function names (most recent call last).

        `stack(0)` asks for no source context. The default reads and caches
        the source line of every frame off disk, which costs ~0.1 ms per
        error for lines nothing here ever looks at — only `co_qualname` is
        used below.
        """
        stack = inspect.stack(0)

        relevant = [
            f for f in stack if f.function not in ("_capture_stack_trace", "__init__")
        ]
        return [frame.frame.f_code.co_qualname for frame in relevant[:depth]]

    def _log(self, level: int) -> None:
        """Log at the level the caller asked for.

        Not every AppError is an incident: MissingModelDataError and
        NoOrbitRelationError document themselves as normal conditions and
        iter_computed_properties provokes them as control flow, so they pass
        `log_level=logging.DEBUG`. This used to hardcode `logger.error`,
        which made a clean run look like a stream of failures.
        """
        sh.logger.log(
            level,
            self.message,
            extra={
                "status_code": self.status_code,
                "error_code": self.error_code,
                "traceback": " -> ".join(self.stack_trace),
            },
        )


class ConfigurationError(AppError):
    """Raised when there's an issue with application configuration.

    Takes `error_code`/`status_code` so subclasses can narrow them — the
    same repair FileError needed, and missed for the same reason:
    EnvironmentVariableError was already passing `status_code`, so
    constructing one raised TypeError instead of the error it was meant to
    report. Nothing raises either today, which is why it went unnoticed
    until the API layer had to give every exception an HTTP status.
    """

    def __init__(
        self,
        message: str = "Configuration error",
        error_code: str = "CONFIG_ERROR",
        status_code: int = sh.utils.enums.ErrorCategory.APPLICATION + 1,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=status_code,
            details=details,
        )


class EnvironmentVariableError(ConfigurationError):
    """Raised when a required environment variable is missing."""

    def __init__(
        self,
        variable_name: str,
        message: Optional[str] = None,
    ) -> None:
        error_msg = (
            message or f"Required environment variable '{variable_name}' is not set"
        )
        super().__init__(
            message=error_msg,
            error_code="ENVIRONMENT_VARIABLE_ERROR",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 2,
            details={"variable": variable_name},
        )
        self.variable_name = variable_name


class InvalidConfigError(AppError):
    """Raised when a `PUT /v1/settings` payload has a field out of range.

    A sibling of `ConfigurationError`, not a subclass: that one is "our
    deployment is broken" (500, nothing the caller sent), this is "the
    settings you submitted are wrong" (422) -- the same split
    `InvalidWorldDataError` draws for world payloads. Every problem is
    collected before raising, matching `MissingRequiredFieldError` and
    `UnknownSpeciesError`'s "name everything wrong at once" convention.
    """

    def __init__(
        self,
        problems: List[str],
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = "Invalid settings: {}".format("; ".join(problems))
        super().__init__(
            message=message,
            error_code="INVALID_CONFIG",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 7,
            details={"problems": problems, **(details or {})},
        )


class FileError(AppError):
    """Base exception for file-related errors.

    Takes `error_code`/`status_code` so subclasses can narrow them. They used
    to be absent here while both subclasses passed them, so constructing
    either raised TypeError instead of the error it was meant to report —
    unnoticed because nothing raised them yet.
    """

    def __init__(
        self,
        file_path: str,
        message: str = "File error",
        error_code: str = "FILE_ERROR",
        status_code: int = sh.utils.enums.ErrorCategory.APPLICATION + 3,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=f"{file_path}: {message}",
            error_code=error_code,
            status_code=status_code,
            details={"file_path": file_path, **(details or {})},
        )
        self.file_path = file_path


class WorldFileNotFoundError(FileError):
    """Raised when a world file is not found.

    Named for the world rather than plainly `FileNotFoundError`, which
    shadowed the builtin — `except FileNotFoundError` inside the package
    would then catch this and miss the OSError it meant.
    """

    def __init__(self, file_path: str) -> None:
        super().__init__(
            file_path=file_path,
            message="File not found",
            error_code="FILE_NOT_FOUND",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 4,
        )


class FilePermissionError(FileError):
    """Raised when there's a file permission issue."""

    def __init__(self, file_path: str, operation: str) -> None:
        super().__init__(
            file_path=file_path,
            message=f"Permission denied for {operation}",
            error_code="FILE_PERMISSION_ERROR",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 5,
            details={"operation": operation},
        )


class MapProjectError(FileError):
    """Raised when a directory cannot serve as a map project.

    Either `map init` was pointed at a directory that already holds
    something, or a later `map` action at one without a readable `map.yml`
    or with a body's SVG gone missing. The path names what to look at.
    """

    def __init__(self, file_path: str, message: str) -> None:
        super().__init__(
            file_path=file_path,
            message=message,
            error_code="MAP_PROJECT_ERROR",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 6,
        )


class PlateDrawingError(MapProjectError):
    """Raised when a body's plates.gpkg cannot be turned into a plate
    reconstruction: a motion arrow on no plate, two arrows for one plate,
    a reserved or clashing plate id. The message names the feature, by its
    layer and fid as QGIS shows them, so it can be found and fixed there.
    """

    def __init__(self, file_path: str, message: str) -> None:
        super().__init__(file_path, message)
        self.error_code = "PLATE_DRAWING_ERROR"
