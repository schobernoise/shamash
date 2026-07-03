from typing import Any, Dict, Optional, Union


class AppError(Exception):
    """Base exception for all application-specific errors.

    All custom exceptions should inherit from this class to ensure
    consistent error handling across the application.

    Attributes:
        message: Human-readable error message
        error_code: Unique error code for categorizing errors
        status_code: HTTP status code (for API responses)
        details: Additional context about the error
    """

    def __init__(
        self,
        message: str = "An application error occurred",
        error_code: Optional[str] = None,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.message = message
        self.error_code = error_code or self.__class__.__name__
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to dictionary for API responses."""
        return {
            "error": self.message,
            "code": self.error_code,
            "status_code": self.status_code,
            "details": self.details,
        }

    def __str__(self) -> str:
        return f"[{self.error_code}] {self.message}"


# ============================================================================
# Configuration Errors
# ============================================================================


class ConfigurationError(AppError):
    """Raised when there's an issue with application configuration."""

    def __init__(
        self,
        message: str = "Configuration error",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="CONFIG_ERROR",
            status_code=500,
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
            details={"variable": variable_name},
        )
        self.variable_name = variable_name


# ============================================================================
# Database Errors
# ============================================================================


class DatabaseError(AppError):
    """Base exception for database-related errors."""

    def __init__(
        self,
        message: str = "Database error occurred",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="DB_ERROR",
            status_code=500,
            details=details,
        )


class DatabaseConnectionError(DatabaseError):
    """Raised when unable to connect to the database."""

    def __init__(
        self,
        connection_string: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> None:
        message = f"Failed to connect to database: {reason or 'unknown reason'}"
        super().__init__(
            message=message,
            details={"connection_string": connection_string, "reason": reason},
        )


class RecordNotFoundError(DatabaseError):
    """Raised when a requested record is not found."""

    def __init__(
        self,
        table_name: str,
        record_id: Union[str, int],
        message: Optional[str] = None,
    ) -> None:
        error_msg = message or f"Record '{record_id}' not found in '{table_name}'"
        super().__init__(
            message=error_msg,
            error_code="RECORD_NOT_FOUND",
            status_code=404,
            details={"table": table_name, "id": record_id},
        )
        self.table_name = table_name
        self.record_id = record_id


class DuplicateRecordError(DatabaseError):
    """Raised when attempting to create a duplicate record."""

    def __init__(
        self,
        table_name: str,
        field: str,
        value: Any,
        message: Optional[str] = None,
    ) -> None:
        error_msg = (
            message or f"Duplicate record in '{table_name}' with {field}='{value}'"
        )
        super().__init__(
            message=error_msg,
            error_code="DUPLICATE_RECORD",
            status_code=409,
            details={"table": table_name, "field": field, "value": value},
        )


# ============================================================================
# Validation Errors
# ============================================================================


class ValidationError(AppError):
    """Raised when data validation fails."""

    def __init__(
        self,
        message: str = "Validation error",
        errors: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            status_code=422,
            details={"errors": errors or {}},
        )
        self.errors = errors or {}


class InputValidationError(ValidationError):
    """Raised when user input fails validation."""

    def __init__(
        self,
        field: str,
        value: Any,
        constraint: str,
    ) -> None:
        message = f"Invalid value '{value}' for field '{field}': {constraint}"
        super().__init__(
            message=message,
            errors={field: [constraint]},
        )
        self.field = field
        self.value = value
        self.constraint = constraint


# ============================================================================
# Authentication & Authorization Errors
# ============================================================================


class AuthenticationError(AppError):
    """Raised when authentication fails."""

    def __init__(
        self,
        message: str = "Authentication failed",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="AUTH_ERROR",
            status_code=401,
            details=details,
        )


class AuthorizationError(AppError):
    """Raised when user lacks permission for an action."""

    def __init__(
        self,
        resource: str,
        action: str,
        user_id: Optional[str] = None,
        message: Optional[str] = None,
    ) -> None:
        error_msg = message or f"User does not have permission to {action} {resource}"
        super().__init__(
            message=error_msg,
            error_code="AUTHORIZATION_ERROR",
            status_code=403,
            details={
                "resource": resource,
                "action": action,
                "user_id": user_id,
            },
        )
        self.resource = resource
        self.action = action
        self.user_id = user_id


class TokenExpiredError(AuthenticationError):
    """Raised when an authentication token has expired."""

    def __init__(self, message: str = "Authentication token has expired") -> None:
        super().__init__(
            message=message,
            error_code="TOKEN_EXPIRED",
            status_code=401,
        )


class InvalidTokenError(AuthenticationError):
    """Raised when an authentication token is invalid."""

    def __init__(self, reason: str = "Invalid token") -> None:
        super().__init__(
            message=f"Authentication failed: {reason}",
            error_code="INVALID_TOKEN",
            status_code=401,
        )


# ============================================================================
# Resource & Service Errors
# ============================================================================


class ResourceError(AppError):
    """Base exception for resource-related errors."""

    def __init__(
        self,
        message: str = "Resource error",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="RESOURCE_ERROR",
            status_code=500,
            details=details,
        )


class ResourceNotFoundError(ResourceError):
    """Raised when a requested resource is not found."""

    def __init__(
        self,
        resource_type: str,
        resource_id: Union[str, int],
        message: Optional[str] = None,
    ) -> None:
        error_msg = message or f"{resource_type} with ID '{resource_id}' not found"
        super().__init__(
            message=error_msg,
            error_code="RESOURCE_NOT_FOUND",
            status_code=404,
            details={"resource_type": resource_type, "resource_id": resource_id},
        )


class ResourceConflictError(ResourceError):
    """Raised when there's a conflict with an existing resource."""

    def __init__(
        self,
        message: str = "Resource conflict",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="RESOURCE_CONFLICT",
            status_code=409,
            details=details,
        )


# ============================================================================
# External Service Errors
# ============================================================================


class ExternalServiceError(AppError):
    """Raised when an external service call fails."""

    def __init__(
        self,
        service_name: str,
        message: str = "External service error",
        status_code: int = 502,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=f"{service_name}: {message}",
            error_code="EXTERNAL_SERVICE_ERROR",
            status_code=status_code,
            details={"service": service_name, **(details or {})},
        )
        self.service_name = service_name


class TimeoutError(ExternalServiceError):
    """Raised when an external service request times out."""

    def __init__(
        self,
        service_name: str,
        timeout_seconds: float,
    ) -> None:
        super().__init__(
            service_name=service_name,
            message=f"Request timed out after {timeout_seconds}s",
            details={"timeout_seconds": timeout_seconds},
        )


# ============================================================================
# Business Logic Errors
# ============================================================================


class BusinessLogicError(AppError):
    """Raised when business rules are violated."""

    def __init__(
        self,
        message: str = "Business rule violation",
        rule: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code="BUSINESS_ERROR",
            status_code=422,
            details={"rule": rule, **(details or {})},
        )
        self.rule = rule


class InsufficientFundsError(BusinessLogicError):
    """Raised when account has insufficient funds."""

    def __init__(
        self,
        account_id: str,
        required: float,
        available: float,
    ) -> None:
        super().__init__(
            message=f"Insufficient funds in account {account_id}",
            rule="INSUFFICIENT_FUNDS",
            details={
                "account_id": account_id,
                "required": required,
                "available": available,
                "shortfall": required - available,
            },
        )


# ============================================================================
# File & I/O Errors
# ============================================================================


class FileError(AppError):
    """Base exception for file-related errors."""

    def __init__(
        self,
        file_path: str,
        message: str = "File error",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=f"{file_path}: {message}",
            error_code="FILE_ERROR",
            status_code=500,
            details={"file_path": file_path, **(details or {})},
        )
        self.file_path = file_path


class FileNotFoundError(FileError):
    """Raised when a file is not found."""

    def __init__(self, file_path: str) -> None:
        super().__init__(
            file_path=file_path,
            message="File not found",
            error_code="FILE_NOT_FOUND",
            status_code=404,
        )


class FilePermissionError(FileError):
    """Raised when there's a file permission issue."""

    def __init__(self, file_path: str, operation: str) -> None:
        super().__init__(
            file_path=file_path,
            message=f"Permission denied for {operation}",
            error_code="FILE_PERMISSION_ERROR",
            details={"operation": operation},
        )


# ============================================================================
# Rate Limiting Errors
# ============================================================================


class RateLimitError(AppError):
    """Raised when rate limit is exceeded."""

    def __init__(
        self,
        limit: int,
        window: int,
        message: Optional[str] = None,
    ) -> None:
        error_msg = (
            message or f"Rate limit exceeded: {limit} requests per {window} seconds"
        )
        super().__init__(
            message=error_msg,
            error_code="RATE_LIMIT_ERROR",
            status_code=429,
            details={"limit": limit, "window": window},
        )


# ============================================================================
# Registry/Factory for error handling
# ============================================================================


class ExceptionRegistry:
    """Registry for mapping error codes to exception classes."""

    _registry: Dict[str, type] = {}

    @classmethod
    def register(cls, error_code: str, exception_class: type) -> None:
        """Register an exception class with an error code."""
        cls._registry[error_code] = exception_class

    @classmethod
    def get_exception(cls, error_code: str) -> Optional[type]:
        """Get exception class by error code."""
        return cls._registry.get(error_code)


# Auto-register exceptions
ExceptionRegistry.register("CONFIG_ERROR", ConfigurationError)
ExceptionRegistry.register("VALIDATION_ERROR", ValidationError)
ExceptionRegistry.register("AUTH_ERROR", AuthenticationError)
ExceptionRegistry.register("DB_ERROR", DatabaseError)


# ============================================================================
# Exception mapping functions
# ============================================================================


def map_exception_to_response(exception: Exception) -> Dict[str, Any]:
    """Map any exception to a standardized response dictionary."""
    if isinstance(exception, AppError):
        return exception.to_dict()

    # Handle common Python exceptions
    if isinstance(exception, ValueError):
        return {
            "error": str(exception),
            "code": "VALUE_ERROR",
            "status_code": 400,
            "details": {},
        }

    if isinstance(exception, TypeError):
        return {
            "error": str(exception),
            "code": "TYPE_ERROR",
            "status_code": 400,
            "details": {},
        }

    # Generic fallback
    return {
        "error": "An unexpected error occurred",
        "code": "INTERNAL_ERROR",
        "status_code": 500,
        "details": {"exception": str(exception)},
    }


def wrap_exception(exception: Exception) -> AppError:
    """Wrap any exception in an AppError."""
    if isinstance(exception, AppError):
        return exception

    return AppError(
        message=str(exception),
        error_code=f"UNWRAPPED_{exception.__class__.__name__}",
        status_code=500,
        details={"original_exception": exception.__class__.__name__},
    )
