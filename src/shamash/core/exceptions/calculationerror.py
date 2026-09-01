import re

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


class MalformedWorldError(InvalidWorldDataError):
    """Raised when a world payload's *shape* is wrong, before any entity exists.

    Everything that used to escape as a bare `KeyError`/`TypeError` from
    inside the loader: no `world` mapping, no `entities` list, an entry that
    isn't a mapping, an entry with no `type` or no `id`. Over HTTP each of
    these is the caller's payload being wrong, so it has to arrive as
    something an error handler can classify rather than as a stray builtin.

    `where` names the position in the payload — "entities[3]" — because an
    entity with no `id` cannot be named any other way.
    """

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
    """Raised when an entry's `type` tag names no loadable model class.

    Names every loadable type at once, the way UnknownSpeciesError names
    every known species: the tag is hand-written, and the useful answer to
    a typo is the list it was meant to be drawn from.
    """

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


#: A number written with an *unsigned* exponent. YAML 1.1 -- which PyYAML
#: implements -- requires a sign there, so `1.26e9` parses as the string
#: "1.26e9" while `1.26e+9` parses as a float. Detecting it is what turns a
#: baffling error into an actionable one.
_UNSIGNED_EXPONENT = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)[eE]\d+$")


class InvalidValueError(InvalidWorldDataError):
    """Raised when a dimensional field is given something that isn't a number.

    The unit was already checked; this is the other half. A field declaring
    an `si_unit` holds a quantity, so a string, list or mapping there cannot
    be converted or computed with -- and nothing downstream tests for it, so
    it used to travel as far as an arithmetic operation and die there as a
    bare TypeError naming neither the entity nor the field.

    The overwhelmingly likely cause is scientific notation with an unsigned
    exponent, which YAML 1.1 parses as a *string*: `1.26e9` is text and
    `1.26e+9` is a float. That has bitten this project already, in its own
    seed world (`Star.mass_loss_rate`), so when the value looks like one the
    message says so outright rather than leaving it to be rediscovered.
    """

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
