from enum import Enum, IntEnum


class InHabitableZone(Enum):
    FULLY = 1
    BORDER = 2
    OUTSIDE = 3


class Life_Support(Enum):
    NO = 1
    SIMPLE = 2
    COMPLEX = 3


class ConceptType(Enum):
    TECHNOLOGY = 1
    BELIEFE = 2
    SOCIALCONSTRUCT = 3
    ECONOMICAL = 4


class EclipsesPossible(Enum):
    YES = 1
    PARTLY = 2
    NO = 3


class ErrorCategory(IntEnum):
    APPLICATION = 1000
    CALCULATION = 2000
    SPACE_TIME = 3000


class PhotosynthesisType(Enum):
    OXYGENIC = "oxygenic"
    ANOXYGENIC = "anoxygenic"
