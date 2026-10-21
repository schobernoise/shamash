import shutil
from pathlib import Path

import shamash as sh


class BaseService:
    @staticmethod
    def default_world_path() -> Path:
        return Path(__file__).resolve().parents[2] / "data" / "default.yml"

    @staticmethod
    def new_world(path: Path, empty: bool = False) -> None:
        if empty:
            Path(path).write_text("world:\n  entities: []\n", encoding="utf-8")
            sh.logger.info("Wrote %s, an empty world", path)
            return
        shutil.copyfile(BaseService.default_world_path(), path)
        sh.logger.info("Wrote %s, a copy of the seed world", path)

    def run(
        self,
        export_path=None,
        input_path=None,
        print_world=True,
        fmt="yaml",
    ) -> dict:

        if not input_path:
            input_path = self.default_world_path()
        loader = sh.services.Worldloader()
        world = loader.load(input_path)
        if export_path is not None:
            loader.export(export_path, fmt=fmt)
        if print_world:
            sh.utils.helpers.print_highlighted(loader.dumps(world, fmt), fmt)
        return world
