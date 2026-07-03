from abc import abstractmethod
from dataclasses import dataclass


@dataclass
class Variable:
    name: str
    slug: str
    description: str
    value: float = 0.0
    unit: str

    @abstractmethod
    def calculation(self, x):
        return x * x
