from typing import Any, Dict, Optional, List
import inspect
import logging

import shamash as sh


class AppError(Exception):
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
        return {
            "error": self.message,
            "code": self.error_code,
            "status_code": self.status_code,
            "details": self.details,
        }

    def __str__(self) -> str:
        return f"[{self.error_code}] {self.message}"

    def _capture_stack_trace(self, depth: int) -> List[str]:
        stack = inspect.stack(0)

        relevant = [
            f for f in stack if f.function not in ("_capture_stack_trace", "__init__")
        ]
        return [frame.frame.f_code.co_qualname for frame in relevant[:depth]]

    def _log(self, level: int) -> None:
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
    def __init__(self, file_path: str) -> None:
        super().__init__(
            file_path=file_path,
            message="File not found",
            error_code="FILE_NOT_FOUND",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 4,
        )


class FilePermissionError(FileError):
    def __init__(self, file_path: str, operation: str) -> None:
        super().__init__(
            file_path=file_path,
            message=f"Permission denied for {operation}",
            error_code="FILE_PERMISSION_ERROR",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 5,
            details={"operation": operation},
        )


class MapProjectError(FileError):
    def __init__(self, file_path: str, message: str) -> None:
        super().__init__(
            file_path=file_path,
            message=message,
            error_code="MAP_PROJECT_ERROR",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 6,
        )


class SampleDataError(FileError):
    def __init__(self, source: str, message: str) -> None:
        super().__init__(
            file_path=source,
            message=message,
            error_code="SAMPLE_DATA_ERROR",
            status_code=sh.utils.enums.ErrorCategory.APPLICATION + 8,
        )


class PlateDrawingError(MapProjectError):

    def __init__(self, file_path: str, message: str) -> None:
        super().__init__(file_path, message)
        self.error_code = "PLATE_DRAWING_ERROR"
