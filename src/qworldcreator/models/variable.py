from abc import abstractmethod
from dataclasses import dataclass
import inspect


@dataclass
class Constant:
    """This Class defines all values that the user types in manually.
    Technically this would be constants, since they are set one time,
    and then stay the same.
    """

    name: str
    slug: str
    description: str
    value: float | list[float] | int
    unit: str


@dataclass
class Variable(Constant):
    """This class is for variables that are calculated of other constants/variables."""

    value: float | list[float] | int = field(init=False)
    args: list

    def __post_init__(self):
        self.value = self.calculation(*self.args)

    @property
    def parameters(self):
        sig = inspect.signature(self.calculation)
        return [(p.name, p.annotation) for p in sig.parameters.values()]

    @abstractmethod
    def calculation(self, x: int):
        """This method needs to be implemented for every variable"""
        return x * x
