from enum import Enum


def _to_plain(value):
    """Reduce a value to something yaml.safe_dump can represent.

    Enum members become their value and tuples become lists, recursively —
    PyYAML's safe dumper refuses both. Covers nested shapes like
    Star.star_color's ((r, g, b), "#RRGGBB") and Star.star_class's
    (STARCLASS.G, 2.9).
    """
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (tuple, list)):
        return [_to_plain(item) for item in value]
    return value
