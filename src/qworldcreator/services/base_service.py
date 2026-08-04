from src.qworldcreator.models.stellar.star import Star
from pprint import pprint

# Have one service that loads all variables
# and provide them as one World Object


class QWorldloader:
    pass


class BaseService:
    def run(self) -> str:
        star = Star(name="Sol", mass=5e9, radius=6e12, description="Hello")
        pprint(star, sort_dicts=False, width=60)
