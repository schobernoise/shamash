from pathlib import Path

import yaml

import shamash as sh

LOCAL_GROUP = Path(__file__).resolve().parents[2] / "data" / "local_group.yml"
HOME = "milky_way"


def add_local_group() -> list[str]:
    entries = yaml.safe_load(LOCAL_GROUP.read_text(encoding="utf-8"))["entities"]
    free = [entry for entry in entries if entry["id"] not in sh.god.world]
    sh.services.Worldloader().load_data({"world": {"entities": free}})
    for star in sh.god.summons_all_of_type(sh.models.Star):
        if star.parent_galaxy is None:
            star.parent_galaxy = HOME
    return [entry["id"] for entry in free]
