from src.qworldcreator.models import variable


# Have one service that loads all variables 
# and provides them as one World Object


class QWorldloader
    pass

class BaseService:
    def run(self) -> str:
        max_age = variable.Variable(
            "Maxmimum Luminosity",
            "max_lum",
            "How long your star will remain on the main sequence, in billions of earth years.",
            0.0,
            "Gyr",
        )
        return max_age.name
