from __future__ import annotations

import contextlib
import copy
import logging

import yaml

import shamash as sh

SEED = yaml.safe_load(
    sh.services.BaseService.default_world_path().read_text(encoding="utf-8")
)


def seed_world(**edits) -> dict:
    known = {entry["type"] for entry in SEED["world"]["entities"]}
    unknown = sorted(set(edits) - known)
    if unknown:
        raise AssertionError(
            "seed world has no {} to edit; it has {}".format(
                ", ".join(unknown), ", ".join(sorted(known))
            )
        )
    data = copy.deepcopy(SEED)
    for entry in data["world"]["entities"]:
        entry.update(edits.get(entry["type"], {}))
    return data


@contextlib.contextmanager
def computed(data=None, diagnostics: bool = False):
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=diagnostics)
        loader.load_data(seed_world() if data is None else data)
        yield loader


def quiet_logging(test) -> None:
    logging.disable(logging.CRITICAL)
    test.addCleanup(logging.disable, logging.NOTSET)
