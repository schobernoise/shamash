"""Re-exports for the shared utilities.

    from qworldcreator.utils import logger, PropertyMeta

`logger` in particular has to be bound here explicitly: any module doing
`from qworldcreator.utils.logger import logger` binds the *module*
qworldcreator.utils.logger as an attribute of this package, so without
the import below `from qworldcreator.utils import logger` silently hands
back the module and `logger.info(...)` fails with AttributeError. Same
trap as `god` in qworldcreator.models — keep the import, keep it last.

Unit enums are deliberately not re-exported here; they have their own
namespace at qworldcreator.utils.units.
"""

from qworldcreator.utils.autorepr import AutoReprMixin
from qworldcreator.utils.decorators import (
    PropertyMeta,
    field_units,
    missing_required_fields,
    property_units,
    required_fields,
    resolve_export_unit,
)
from qworldcreator.utils.logger import configure_logging, logger

__all__ = [
    "AutoReprMixin",
    "PropertyMeta",
    "configure_logging",
    "field_units",
    "logger",
    "missing_required_fields",
    "property_units",
    "required_fields",
    "resolve_export_unit",
]
