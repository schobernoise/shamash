from pathlib import Path

import yaml

import shamash as sh

PRESETS = ("desert", "hothouse", "ice", "ocean", "jungle")
DIRECTORY = Path(sh.__file__).resolve().parent / "data" / "presets"


def read(name: str) -> dict:
    if name not in PRESETS:
        raise sh.core.exceptions.MapProjectError(
            str(DIRECTORY / "{}.yml".format(name)),
            "is no preset; the presets are {}".format(", ".join(PRESETS)),
        )
    return yaml.safe_load((DIRECTORY / "{}.yml".format(name)).read_text(encoding="utf-8"))


def write_world(name: str, target: Path) -> None:
    world = yaml.safe_load(sh.services.BaseService.default_world_path().read_text(encoding="utf-8"))
    entities = {entity["id"]: entity for entity in world["world"]["entities"]}
    for entity_id, fields in read(name)["world"].items():
        entities[entity_id].update(fields)
    Path(target).write_text(
        yaml.safe_dump(world, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    sh.logger.info("Wrote %s, the seed world as the %s preset", target, name)


def map_settings(name: str) -> dict:
    return read(name)["map"]
