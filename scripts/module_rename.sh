#!/bin/bash
set -euo pipefail

if [ $# -ne 2 ]; then
    echo "Usage: $0 <old_package_name> <new_package_name>"
    exit 1
fi

OLD_NAME="$1"
NEW_NAME="$2"

# Ensure we are at the repo root (pyproject.toml must exist)
if [ ! -f "pyproject.toml" ]; then
    echo "Error: pyproject.toml not found in the current directory." >&2
    exit 1
fi

# Replace all occurrences of OLD_NAME with NEW_NAME in pyproject.toml
# Portable in-place sed (handles GNU and BSD/macOS)
if sed --version 2>/dev/null | grep -q GNU; then
    sed -i "s/${OLD_NAME}/${NEW_NAME}/g" pyproject.toml
    sed -i "s/${OLD_NAME}/${NEW_NAME}/g" Makefile
else
    sed -i '' "s/${OLD_NAME}/${NEW_NAME}/g" pyproject.toml
    sed -i '' "s/${OLD_NAME}/${NEW_NAME}/g" Makefile
fi

# Rename the package directory inside src/
SRC_DIR="src"
OLD_DIR="${SRC_DIR}/${OLD_NAME}"
NEW_DIR="${SRC_DIR}/${NEW_NAME}"

if [ ! -d "$OLD_DIR" ]; then
    echo "Error: Directory $OLD_DIR does not exist." >&2
    exit 1
fi

if [ -e "$NEW_DIR" ]; then
    echo "Error: $NEW_DIR already exists." >&2
    exit 1
fi

mv "$OLD_DIR" "$NEW_DIR"

echo "Successfully renamed package from '$OLD_NAME' to '$NEW_NAME'."
