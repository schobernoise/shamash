from dataclasses import dataclass, field

import shamash as sh


class Exist:
    """This class was just a little experiment,
    waiting to be used."""

    def __init__(self, **kwargs) -> None:
        for k, val in kwargs.items():
            # print(k, val)
            setattr(self, k, val)


@dataclass(kw_only=True, repr=False)
class Metaphysical(sh.utils.AutoReprMixin):
    _id: str = field(
        default_factory=str
    )  # Is not required here, because it will be set in god.creates()
    # Declared once here rather than per-subclass, unlike mass/density/etc:
    # every entity type inherits name/description unchanged, so a
    # description declared here reaches every type's schema via the
    # dataclasses.fields(cls) MRO walk describe_entities() already does.
    name: str = field(
        default_factory=str,
        metadata={
            "description": "A human-readable label, shown alongside the "
            "id in the app. Optional -- the id is what other entities "
            "actually reference."
        },
    )
    description: str = field(
        default_factory=str,
        metadata={
            "description": "Free-text notes about this entity. Not read "
            "by any calculation."
        },
    )


@dataclass(kw_only=True, repr=False)
class Physical:
    """These properties are required for existing physical objects."""

    mass: float


@dataclass(kw_only=True, repr=False)
class Object(Metaphysical, Physical):
    position: tuple = field(
        default_factory=tuple,
        metadata={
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
