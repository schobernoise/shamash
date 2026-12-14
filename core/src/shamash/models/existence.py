from dataclasses import dataclass, field

import shamash as sh


class Exist:
    def __init__(self, **kwargs) -> None:
        for k, val in kwargs.items():
            setattr(self, k, val)


@dataclass(kw_only=True, repr=False)
class Metaphysical(sh.utils.AutoReprMixin):
    _id: str = field(default_factory=str)
    name: str = field(
        default_factory=str,
        metadata={
            "docs": "property-name",
            "description": "A human-readable label, shown alongside the "
            "id in the app. Optional -- the id is what other entities "
            "actually reference."
        },
    )
    description: str = field(
        default_factory=str,
        metadata={
            "docs": "property-description",
            "description": "Free-text notes about this entity. Not read "
            "by any calculation."
        },
    )


@dataclass(kw_only=True, repr=False)
class Physical:
    mass: float


@dataclass(kw_only=True, repr=False)
class Object(Metaphysical, Physical):
    position: tuple = field(
        default_factory=tuple,
        metadata={
            "docs": "property-position",
            "description": "An (x, y, z) position in metres, for "
            "straight-line distance between two entities. Not populated "
            "by anything today -- always empty in practice. Every "
            "distance in this app is instead derived from orbital "
            "elements (semi_major_axis, eccentricity)."
        },
    )


@dataclass(kw_only=True, repr=False)
class Concept(Metaphysical):
    type: sh.utils.enums.ConceptType = field()
