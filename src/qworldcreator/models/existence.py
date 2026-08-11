from dataclasses import dataclass, field

from qworldcreator.utils import enums
from qworldcreator.utils.autorepr import AutoReprMixin


class Exist:
    """This class was just a little experiment,
    waiting to be used."""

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
    """These properties are required for existing physical objects.

    `density` and `radius` are intentionally not shared fields here: some
    subclasses (e.g. Star) take radius as an input and derive density from
    it, while others (e.g. Planet, Moon) take density as an input and derive
    radius from it — declaring both as raw fields here would collide with
    whichever one a subclass wants to define as a computed `@property`.
    """

    mass: float


@dataclass(kw_only=True, repr=False)
class Object(Metaphysical, Physical):
    position: tuple = field(default_factory=tuple)


@dataclass(kw_only=True, repr=False)
class Concept(Metaphysical):
    type: enums.ConceptType = field()
