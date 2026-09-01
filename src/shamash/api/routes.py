"""The routers. World endpoints land here; liveness is the one already here."""

from __future__ import annotations

import shamash as sh
from fastapi import APIRouter

router = APIRouter()


@router.get(
    "/healthz",
    tags=["meta"],
    summary="Liveness",
    response_model=dict,
)
def healthz() -> dict:
    """Confirm the process is up and can answer.

    Deliberately does no work: it does not load the seed world or touch the
    registry, because a liveness probe that computes a world would report a
    slow dependency as a dead process and get the container restarted.
    """
    return {"status": "ok", "version": sh.settings.get_version()}
