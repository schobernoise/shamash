from enum import Enum


class InHabitableZone(Enum):
    FULLY = 1
    BORDER = 2
    OUTSIDE = 3


class Life_Support(Enum):
    NO = 1
    SIMPLE = 2
    COMPLEX = 3
