#!/usr/bin/env bash
set -euo pipefail

DESKTOP="$(cd "$(dirname "$0")/.." && pwd)"
WORKSPACE="$(dirname "$DESKTOP")"
NATUREDYNAMICS="${NATUREDYNAMICS:-$(dirname "$WORKSPACE")/naturedynamics}"
IMAGE=shamash-desktop-build:ubuntu22.04

docker build -q -t "$IMAGE" "$DESKTOP/packaging"
mkdir -p "$DESKTOP/release"
docker run --rm \
    -v "$WORKSPACE:/src/shamash:ro" -v "$NATUREDYNAMICS:/src/naturedynamics:ro" -v "$DESKTOP/release:/out" \
    -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" \
    "$IMAGE" bash /src/shamash/desktop/packaging/build-in-container.sh
ls -la "$DESKTOP/release"
