import os
import sys
import time
from enum import Enum
from pathlib import Path

from rich.console import Console
from rich.syntax import Syntax

REPLACE_ATTEMPTS = 10
REPLACE_PAUSE = 0.1


def print_highlighted(text: str, syntax: str = "yaml") -> None:
    console = Console()
    if not console.is_terminal:
        sys.stdout.write(text)
        return
    console.print(
        Syntax(text, syntax, background_color="default"),
        crop=False,
        soft_wrap=True,
    )


def _to_plain(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (tuple, list)):
        return [_to_plain(item) for item in value]
    return value


def write_if_changed(path: Path, text: str) -> bool:
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8")
    return True


def replace_file(temporary: Path, target: Path) -> None:
    for attempt in range(REPLACE_ATTEMPTS):
        try:
            os.replace(temporary, target)
            return
        except PermissionError:
            if attempt == REPLACE_ATTEMPTS - 1:
                temporary.unlink(missing_ok=True)
                raise
            time.sleep(REPLACE_PAUSE)
