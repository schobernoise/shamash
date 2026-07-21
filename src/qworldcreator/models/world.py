from dataclasses import dataclass
from enum import Enum

from from src.qworldcreator.variable import Variable, Constant

@dataclass
class World:
    name: str
    description: str
    constants: list[Constant]
    variables: list[Variable]
    metadata: Metadata


@dataclass
class Metadata:
    crs: str
    supports_life: Life_Support


class Life_Support(Enum):
    NO = 1
    SIMPLE = 2
    COMPLEX = 3



