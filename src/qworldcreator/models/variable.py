from abc import abstractmethod
from dataclasses import dataclass


@dataclass
class Constant:
    name: str
    slug: str
    description: str
    value: float
    unit: str


@dataclass
class Variable(Constant):

    @abstractmethod
    def calculation(self, x):
        return x * x
