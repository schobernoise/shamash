from dataclasses import dataclass, field

from qworldcreator.utils import enums


class Exist:
    def __init__(self, **kwargs) -> None:
        for k, val in kwargs.items():
            # print(k, val)
            setattr(self, k, val)


@dataclass(kw_only=True)
class Metaphysical:
    name: str = field(default_factory=str)
    description: str = field(default_factory=str)


@dataclass(kw_only=True)
class Physical:
    """These properties are required for existing physical objects."""

    mass: float
    radius: float


@dataclass(kw_only=True)
class Object(Metaphysical, Physical):
    position: tuple = field(default_factory=tuple)


@dataclass(kw_only=True)
class Concept(Metaphysical):
    type: enums.ConceptType = field()
