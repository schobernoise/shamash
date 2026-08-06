from dataclasses import dataclass, field

from qworldcreator.utils import enums
from qworldcreator.utils.autorepr import AutoReprMixin


class Exist:
    def __init__(self, **kwargs) -> None:
        for k, val in kwargs.items():
            # print(k, val)
            setattr(self, k, val)


@dataclass(kw_only=True, repr=False)
class Metaphysical(AutoReprMixin):
    _id: str = field(
        default_factory=str
    )  # Is not required here, because it will be set in god.creates()
    name: str = field(default_factory=str)
    description: str = field(default_factory=str)


@dataclass(kw_only=True, repr=False)
class Physical:
    """These properties are required for existing physical objects."""

    mass: float
    hill_radius: float = field(default_factory=float)
    density: float = field(default_factory=float)


@dataclass(kw_only=True, repr=False)
class Object(Metaphysical, Physical):
    position: tuple = field(default_factory=tuple)


@dataclass(kw_only=True, repr=False)
class Concept(Metaphysical):
    type: enums.ConceptType = field()
