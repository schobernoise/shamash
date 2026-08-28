from pathlib import Path
import shutil

import shamash as sh


class BaseService:
    def run(
        self,
        export_path=None,
        input_path=None,
        initialize_path=None,
        print_world=True,
    ) -> dict:
        """Load a world into the god registry and return it."""
        # sh.logger.info("Base Service Run")

        if not input_path:
            # parents[2] is the package root (this file lives in
            # services/base/), where data/ sits.
            input_path = Path(__file__).resolve().parents[2] / "data" / "default.yml"
        loader = sh.services.Worldloader()
        world = loader.load(input_path)
        # TODO: Make intialize exclusive, so only base.yaml is taken
        if initialize_path:
            shutil.copy(input_path, initialize_path)
            return world
        if export_path is not None:
            loader.export(export_path)
        if print_world:
            sh.utils.helpers.print_yaml(loader.dumps(world))
        return world
