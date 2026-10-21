#!/usr/bin/env bash
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
WORKSPACE="$(dirname "$REPO")"
NATUREDYNAMICS="${NATUREDYNAMICS:-$(dirname "$WORKSPACE")/naturedynamics}"
IMAGE=shamash-build:ubuntu22.04

docker build -q -t "$IMAGE" "$REPO/packaging"
mkdir -p "$REPO/dist"
docker run --rm \
    -v "$WORKSPACE:/src/shamash:ro" -v "$NATUREDYNAMICS:/src/naturedynamics:ro" -v "$REPO/dist:/out" \
    -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" \
    "$IMAGE" bash /src/shamash/shamash-gui/packaging/build-in-container.sh
ls -la "$REPO/dist"
