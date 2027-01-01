import re

import shamash as sh
from typing import Any, Dict, Optional


class InvalidWorldDataError(sh.core.exceptions.AppError):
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


class MalformedWorldError(InvalidWorldDataError):
    def __init__(
        self,
        problem: str,
        where: str = "world",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message="{}: {}".format(where, problem),
            error_code="MALFORMED_WORLD",
            status_code=sh.utils.enums.ErrorCategory.CALCULATION + 3,
            details={"where": where, "problem": problem, **(details or {})},
        )


class UnknownEntityTypeError(InvalidWorldDataError):
    def __init__(
        self,
        entity_type: str,
        known: list,
        where: str = "world",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message="{}: '{}' is not a loadable entity type. Known types: {}.".format(
                where, entity_type, ", ".join(sorted(known))
            ),
            error_code="UNKNOWN_ENTITY_TYPE",
            status_code=sh.utils.enums.ErrorCategory.CALCULATION + 4,
            details={
                "where": where,
                "entity_type": entity_type,
                "known_types": sorted(known),
                **(details or {}),
            },
        )


class InvalidUnitError(InvalidWorldDataError):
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


_UNSIGNED_EXPONENT = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)[eE]\d+$")


class InvalidValueError(InvalidWorldDataError):
    def __init__(
        self,
        entity_type: str,
        entity_id: str,
        field_name: str,
        value: Any,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        message = "{} '{}' field '{}': expected a number, got {} {!r}.".format(
            entity_type, entity_id, field_name, type(value).__name__, value
        )
        if isinstance(value, str) and _UNSIGNED_EXPONENT.match(value.strip()):
            message += (
                " YAML reads an unsigned exponent as text -- write {}e+{}"
                " rather than {}.".format(
                    *value.strip().lower().split("e"), value.strip()
                )
            )
        super().__init__(
            message=message,
            error_code="INVALID_VALUE",
            status_code=sh.utils.enums.ErrorCategory.CALCULATION + 5,
            details={
                "entity_type": entity_type,
                "entity_id": entity_id,
                "field": field_name,
                "value": value if isinstance(value, (str, int, float)) else repr(value),
                **(details or {}),
            },
        )


class InvalidChoiceError(InvalidWorldDataError):
    def __init__(
        self,
        entity_type: str,
        entity_id: str,
        field_name: str,
        value: Any,
        choices: list,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message="{} '{}' field '{}': {!r} is not one of {}.".format(
                entity_type, entity_id, field_name, value, ", ".join(choices)
            ),
            error_code="INVALID_CHOICE",
            status_code=sh.utils.enums.ErrorCategory.CALCULATION + 8,
            details={
                "entity_type": entity_type,
                "entity_id": entity_id,
                "field": field_name,
                "value": value if isinstance(value, (str, int, float)) else repr(value),
                "choices": choices,
                **(details or {}),
            },
        )


class ValueOutOfRangeError(InvalidWorldDataError):
    def __init__(
        self,
        entity_type: str,
        entity_id: str,
        field_name: str,
        value: float,
        bounds: tuple,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        minimum, exclusive_minimum, maximum = bounds
        allowed = " and ".join(
            limit
            for limit in (
                None if minimum is None else "at least {:g}".format(minimum),
                (
                    None
                    if exclusive_minimum is None
                    else "above {:g}".format(exclusive_minimum)
                ),
                None if maximum is None else "at most {:g}".format(maximum),
            )
            if limit
        )
        super().__init__(
            message="{} '{}' field '{}': {:g} is out of range, it must be {}.".format(
                entity_type, entity_id, field_name, value, allowed
            ),
            error_code="VALUE_OUT_OF_RANGE",
            status_code=sh.utils.enums.ErrorCategory.CALCULATION + 7,
            details={
                "entity_type": entity_type,
                "entity_id": entity_id,
                "field": field_name,
                "value": value,
                "minimum": minimum,
                "exclusive_minimum": exclusive_minimum,
                "maximum": maximum,
                **(details or {}),
            },
        )


class TargetUnreachableError(sh.core.exceptions.AppError):
    def __init__(
        self,
        field: str,
        means: Dict[float, float],
        target: float,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        nearest = [
            pick(side, key=means.get)
            for pick, side in (
                (max, [v for v in means if means[v] < target]),
                (min, [v for v in means if means[v] >= target]),
            )
            if side
        ]
        message = "No {} found for a mean of {:.1f} C; the nearest: {}.".format(
            field,
            target - 273.15,
            " and ".join(
                "{:.1f} C".format(means[v] - 273.15) for v in nearest
            ),
        )
        super().__init__(
            message=message,
            error_code="TARGET_UNREACHABLE",
            status_code=sh.utils.enums.ErrorCategory.CALCULATION + 6,
            details={
                "field": field,
                "nearest": {value: means[value] for value in nearest},
                "target": target,
                **(details or {}),
            },
        )
