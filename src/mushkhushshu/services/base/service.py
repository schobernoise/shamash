from pathlib import Path
import shutil

import mushkhushshu as mk


class BaseService:
    def run(
        self,
        export_path=None,
        input_path=None,
        initialize_path=None,
        print_world=True,
    ) -> dict:
        """Load a world into the god registry and return it.

        input_path: world YAML to load (defaults to data/default.yml).
        initialize_path: copy the input world here to seed a new one, then
            return without exporting or printing.
        export_path: also write the loaded world to this path as YAML.
        print_world: also write that same YAML to stdout — it comes from
            Worldloader.dumps(), the same renderer export uses, so the
            printed and written forms are identical. Syntax-highlighted
            via rich when stdout is a terminal, plain when redirected.
        """
        if not input_path:
            # parents[2] is the package root (this file lives in
            # services/base/), where data/ sits.
            input_path = Path(__file__).resolve().parents[2] / "data" / "default.yml"
        loader = mk.services.Worldloader()
        world = loader.load(input_path)
        # TODO: Make intialize exclusive, so only base.yaml is taken
        if initialize_path:
            shutil.copy(input_path, initialize_path)
            return world
        if export_path is not None:
            loader.export(export_path)
        if print_world:
            mk.utils.helpers.print_yaml(loader.dumps(world))
        return world
