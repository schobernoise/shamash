from __future__ import annotations

import threading
from typing import Any, Dict

import shamash as sh
import shamash_server as srv

IDLE, RUNNING, FAILED = "idle", "running", "failed"

_download: Dict[str, Any] = {
    "state": IDLE,
    "done_mb": 0,
    "total_mb": None,
    "error": None,
}
_starting = threading.Lock()


def known(template: str) -> None:
    if template not in sh.services.templates.TEMPLATES:
        raise srv.errors.UnknownTemplateError(template, sh.services.templates.TEMPLATES)


def status(template: str) -> Dict[str, Any]:
    known(template)
    return {"template": template, "cached": sh.services.templates.cached(), **_download}


def _progress(done: int, total: int, label: str | None = None) -> None:
    _download.update(done_mb=done, total_mb=total)


def _install() -> None:
    try:
        sh.services.templates.install(_progress)
        _download.update(state=IDLE, error=None)
    except Exception as error:
        sh.logger.error("downloading the Earth template failed: %s", error)
        _download.update(state=FAILED, error=getattr(error, "message", str(error)))


def download(template: str) -> Dict[str, Any]:
    known(template)
    with _starting:
        if not sh.services.templates.cached() and _download["state"] != RUNNING:
            _download.update(state=RUNNING, done_mb=0, total_mb=None, error=None)
            threading.Thread(target=_install, daemon=True).start()
    return status(template)
