import math
from pathlib import Path

import yaml
from naturedynamics import constants as nd_constants

import shamash as sh

LOCAL_GROUP = Path(__file__).resolve().parents[2] / "data" / "local_group.yml"
HOME = "milky_way"
PC = nd_constants.PARSEC
KPC = 1e3 * PC
# GRAVITY 2019, https://doi.org/10.1051/0004-6361/201935656; Bennett & Bovy 2019,
# https://doi.org/10.1093/mnras/sty2813; 180° puts the Sun on the -x side, as in McConnachie's frame
SUN_PLACE = {
    "galactic_radius": 8.178 * KPC,
    "galactic_azimuth": math.pi,
    "galactic_height": 20.8 * PC,
}


def add_local_group() -> list[str]:
    entries = yaml.safe_load(LOCAL_GROUP.read_text(encoding="utf-8"))["entities"]
    free = [entry for entry in entries if entry["id"] not in sh.god.world]
    sh.services.Worldloader().load_data({"world": {"entities": free}})
    for star in sh.god.summons_all_of_type(sh.models.Star):
        if star.parent_galaxy is None:
            star.parent_galaxy = HOME
            if star.galactic_radius is None:
                for name, value in SUN_PLACE.items():
                    setattr(star, name, value)
    return [entry["id"] for entry in free]
