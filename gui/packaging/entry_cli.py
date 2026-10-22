import sys

from shamash.cli import main
from shamash_gui import update

if __name__ == "__main__":
    update.remove_leftovers()
    if sys.argv[1:2] == ["self-update"]:
        sys.exit(update.command(sys.argv[2:]))
    sys.exit(main())
