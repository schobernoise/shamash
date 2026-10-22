import sys

from shamash_gui import update
from shamash_gui.app import main

if __name__ == "__main__":
    update.remove_leftovers()
    sys.exit(main())
