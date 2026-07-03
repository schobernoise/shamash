from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    import tomli as tomllib


@lru_cache(maxsize=1)
def _load_pyproject() -> Dict[str, Any]:
    root = Path(__file__).resolve().parents[2]
    with (root / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)


__version__ = _load_pyproject().get("project", {}).get("version", "0.0.0")
