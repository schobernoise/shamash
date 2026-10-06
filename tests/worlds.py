"""Fixtures: shamash-core's seed world, loaded the way a request loads it.

A trimmed copy of shamash-core's `tests/worlds.py` -- only what the API tests
use. Deliberately a copy rather than a test helper exported from core: the
engine's public API should not grow to serve another repo's test suite.

Not named `test_*`, so `unittest discover` skips it.
"""

from __future__ import annotations

import contextlib
import copy
import logging

import yaml

import shamash as sh

#: The seed world, parsed once. Never handed out directly -- `seed_world()`
#: deep-copies it, so a test that edits a nested dict cannot poison the next.
SEED = yaml.safe_load(
    sh.services.BaseService.default_world_path().read_text(encoding="utf-8")
)


def seed_world(**edits) -> dict:
    """The seed world as a mapping, with per-*type* field edits applied.

        seed_world(Star={"mass": {"value": 0.3, "unit": "MSol"}})

    Keyed by entity type rather than by id because the seed world holds
    exactly one of each, which is what lets a perturbation sweep read as one
    line per case. An unknown type name is a typo, not a no-op.
    """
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
    """Load a world into its own `god.scope()` and yield the loader.

    The scope is not optional politeness: `to_dict` reaches back into the
    registry through `orbit.orbital_distance_unit`, so a dump outside the
    scope that loaded it resolves against the wrong world. Entities come
    from `sh.god.summons(...)` inside the block.
    """
    with sh.god.scope():
        loader = sh.services.Worldloader(diagnostics=diagnostics)
        loader.load_data(seed_world() if data is None else data)
        yield loader


def quiet_logging(test) -> None:
    """Silence app logging for one test, restored on the way out.

    `AppError.__init__` logs on construction, so the error-path tests would
    otherwise bury the results under a hundred tracebacks. Call it from
    setUp; the cleanup is registered here so it can never be left disabled.
    """
    logging.disable(logging.CRITICAL)
    test.addCleanup(logging.disable, logging.NOTSET)
