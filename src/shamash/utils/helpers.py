import sys
from enum import Enum

from rich.console import Console
from rich.syntax import Syntax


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
