from pathlib import Path
import shutil

import shamash as sh


class BaseService:
    @staticmethod
    def default_world_path() -> Path:
        """The seed world shipped inside the installed package.

        Resolved relative to this module, never to the working directory,
        so it is found from a wheel with no source tree around it —
        `parents[2]` counts from services/base/ to the package root, where
        data/ sits, and breaks silently if this module ever moves depth.
        `pyproject.toml` declares data/*.yml as package data so it is
        actually there.
        """
        return Path(__file__).resolve().parents[2] / "data" / "default.yml"

    def run(
        self,
        export_path=None,
        input_path=None,
        initialize_path=None,
        print_world=True,
        fmt="yaml",
    ) -> dict:
        """Load a world into the god registry and return it."""
        # sh.logger.info("Base Service Run")

        if not input_path:
            input_path = self.default_world_path()
        loader = sh.services.Worldloader()
        world = loader.load(input_path)
        # TODO: Make intialize exclusive, so only base.yaml is taken
        if initialize_path:
            shutil.copy(input_path, initialize_path)
            return world
        if export_path is not None:
            loader.export(export_path, fmt=fmt)
        if print_world:
            sh.utils.helpers.print_highlighted(loader.dumps(world, fmt), fmt)
        return world
