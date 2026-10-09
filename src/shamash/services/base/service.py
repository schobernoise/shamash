from pathlib import Path
import shutil

import shamash as sh


class BaseService:
    @staticmethod
    def default_world_path() -> Path:
        return Path(__file__).resolve().parents[2] / "data" / "default.yml"

    def run(
        self,
        export_path=None,
        input_path=None,
        initialize_path=None,
        print_world=True,
        fmt="yaml",
    ) -> dict:
        if not input_path:
            input_path = self.default_world_path()
        loader = sh.services.Worldloader()
        world = loader.load(input_path)
        if initialize_path:
            shutil.copy(input_path, initialize_path)
            return world
        if export_path is not None:
            loader.export(export_path, fmt=fmt)
        if print_world:
            sh.utils.helpers.print_highlighted(loader.dumps(world, fmt), fmt)
        return world
