import sys
from enum import Enum

from rich.console import Console
from rich.syntax import Syntax


def print_highlighted(text: str, syntax: str = "yaml") -> None:
    """Write text to stdout, syntax-highlighted when stdout is a terminal.

    `syntax` is a rich lexer name, and the CLI passes the output format
    straight through as one. rich never raises on a name it does not know,
    so csv simply renders unhighlighted rather than needing a mapping here.

    Highlighting is skipped whenever stdout isn't a TTY, so redirected
    output stays byte-identical to what Worldloader.export writes and
    `shamash -p > world.yml` still produces a loadable file. Writing
    the string directly rather than via print() matters too — print()
    would append a second newline that the exported file doesn't have.

    background_color="default" keeps the terminal's own background
    instead of painting a block of the theme's colour behind the dump.
    crop/soft_wrap matter more than they look. Rich crops renderables to
    the console width by default, so in a terminal narrower than the
    longest line a full-precision float would be silently truncated — the
    dump would still parse as YAML while holding different numbers.
    soft_wrap leaves each logical line whole and lets the terminal reflow
    it, which keeps the text copy-pastable; rich's own word wrapping
    would insert real newlines mid-value and break the structure.
    """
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
    """Reduce a value to something yaml.safe_dump can represent.

    Enum members become their value and tuples become lists, recursively —
    PyYAML's safe dumper refuses both. Covers nested shapes like
    Star.star_color's ((r, g, b), "#RRGGBB") and Star.star_class's
    (STARCLASS.G, 2.9).
    """
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (tuple, list)):
        return [_to_plain(item) for item in value]
    return value
