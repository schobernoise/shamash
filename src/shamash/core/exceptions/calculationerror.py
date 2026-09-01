import shamash as sh
from typing import Any, Dict, Optional


class InvalidWorldDataError(sh.core.exceptions.AppError):
    """Raised when a world file's *content* is malformed.

    Distinct from MissingRequiredFieldError, which is about a field being
    absent: this covers a field that is present but cannot be read as what
    it claims to be. Both are the caller's input being wrong rather than
    the model failing, which is why they carry their own category.
    """

    def __init__(
        self,
        message: str = "World data is invalid.",
        error_code: str = "INVALID_WORLD_DATA",
        status_code: int = sh.utils.enums.ErrorCategory.CALCULATION + 1,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=status_code,
            details=details,
        )


class InvalidUnitError(InvalidWorldDataError):
    """Raised when a `{value, unit}` pair names a unit that cannot apply.

    Two ways to get here, and the second is the quiet one:

    * The symbol belongs to no unit family at all — `unit_from_symbol` used
      to let a bare ValueError escape, with no mention of which entity or
      field it came from.
    * The symbol is a real unit of the *wrong dimension* for the field.
      `mass: {value: 1.0, unit: km}` used to load as 1000.0 kg without a
      word, because to_si only ever sees the unit it was handed and the
      declared si_unit was never consulted. That is a wrong world, silently
      computed and silently exported.
    """

    def __init__(
        self,
        entity_type: str,
        entity_id: str,
        field_name: str,
        symbol: str,
        expected: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        where = "{} '{}' field '{}'".format(entity_type, entity_id, field_name)
        if expected is None:
            message = "{}: '{}' is not a known unit symbol.".format(where, symbol)
        else:
            message = (
                "{}: unit '{}' does not measure {}, which is what this field "
                "holds.".format(where, symbol, expected)
            )
        super().__init__(
            message=message,
            error_code="INVALID_UNIT",
            status_code=sh.utils.enums.ErrorCategory.CALCULATION + 2,
            details={
                "entity_type": entity_type,
                "entity_id": entity_id,
                "field": field_name,
                "unit": symbol,
                "expected_dimension": expected,
                **(details or {}),
            },
        )
