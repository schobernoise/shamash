"""Fixtures for the suite: the seed world, and the three ways tests use it.

Every test here loads `data/default.yml` and asserts what comes out. There
are no mocks of model collaborators: the physics is a pure function of the
world file, so running it *is* the test, and these helpers only make that
one line long.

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


def seed_entry(entity_type: str) -> dict:
    """The seed world's entry of a type, for building an edit off its values.

    A perturbation that changes one key of a mapping field needs the other
    keys intact -- dropping four species from atm_composition would test
    something nobody meant to test.
    """
    for entry in SEED["world"]["entities"]:
        if entry["type"] == entity_type:
            return copy.deepcopy(entry)
    raise AssertionError("seed world has no {}".format(entity_type))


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


def scripted(**answers):
    """An `ask` callable that answers from a dict and refuses to improvise.

    A question it was not given is an `AssertionError` naming it, never a
    default: a service that grows a new question would otherwise pass the
    suite silently, which is the one thing an injected asker makes easy to
    get wrong.
    """

    def ask(questions: list) -> dict:
        missing = [q["name"] for q in questions if q["name"] not in answers]
        if missing:
            raise AssertionError(
                "unexpected question(s): {}. Asked: {}".format(
                    ", ".join(missing), "; ".join(q["question"] for q in questions)
                )
            )
        return {q["name"]: answers[q["name"]] for q in questions}

    return ask


def clean_process_world(test) -> None:
    """Empty the process-wide registry after a test, and assert it started so.

    `BaseService.run` deliberately loads into the ambient world rather than a
    scope -- the CLI has no concurrency to isolate from -- so any test that
    goes through `cli.main` leaves entities behind for the next one. Call it
    from setUp in those tests; everything using `computed()` is already
    isolated by `god.scope()` and needs nothing.
    """
    test.assertEqual(sh.god.world, {}, "a previous test leaked into the process world")
    test.addCleanup(sh.god.reset)


def quiet_logging(test) -> None:
    """Silence app logging for one test, restored on the way out.

    `AppError.__init__` logs on construction, so the error-path tests would
    otherwise bury the results under a hundred tracebacks. Call it from
    setUp; the cleanup is registered here so it can never be left disabled.
    """
    logging.disable(logging.CRITICAL)
    test.addCleanup(logging.disable, logging.NOTSET)
