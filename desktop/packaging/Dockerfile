FROM ubuntu:22.04

ARG NODE_VERSION=24.21.0

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates binutils curl xz-utils git \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz" \
        | tar -xJ -C /usr/local --strip-components=1

COPY --from=ghcr.io/astral-sh/uv:0.12.1 /uv /usr/local/bin/uv
