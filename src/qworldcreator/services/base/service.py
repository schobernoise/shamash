from pathlib import Path
from pprint import pprint
import shutil

from qworldcreator.services.world.service import Worldloader


class BaseService:
    def run(self, export_path=None, input_path=None, initialize_path=None) -> dict:
        """Load data/default.yml into the god registry and return it."""
        if not input_path:
            # parents[2] is the package root (this file lives in
            # services/base/), where data/ sits.
            input_path = Path(__file__).resolve().parents[2] / "data" / "default.yml"
        loader = Worldloader()
        world = loader.load(input_path)
        if initialize_path:
            shutil.copy(input_path, initialize_path)
            return world
        if export_path is not None:
            loader.export(export_path)
        pprint(world, sort_dicts=False, width=60)
        return world
