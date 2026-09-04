# `naturedynamics` (declared in pyproject.toml) is a public repo, fetched
# over plain HTTPS -- no credentials, no SSH agent, no BuildKit SSH mount.
# Verified anonymously reachable with `git ls-remote
# https://dev.fs.or.at/schobernoise/naturedynamics.git`. If this ever moves
# back to a private/SSH-only remote, this build needs SSH forwarding again
# (see git history around 2026-09 for the mount=type=ssh version).

FROM python:3.12-slim AS build

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# Only what `pip install .` needs to resolve and build the package --
# nothing here changes on an ordinary edit, so this layer stays cached.
COPY pyproject.toml README.md ./
COPY src ./src

RUN python -m venv /venv \
    && /venv/bin/pip install --no-cache-dir --upgrade pip \
    && /venv/bin/pip install --no-cache-dir .

# ------------------------------------------------------------------------

FROM python:3.12-slim AS runtime
COPY --from=build /venv /venv
ENV PATH="/venv/bin:${PATH}"
# 0.0.0.0: this container has nothing to bind loopback against. Port comes
# from the image default (8000); override SHAMASH_API_PORT if it changes.
ENV SHAMASH_API_HOST=0.0.0.0
# config.yml/shamash.log default to cwd-relative paths (SHAMASH_CONFIG_PATH,
# settings.log_file); without an explicit WORKDIR this stage's cwd is `/`,
# which works but isn't a sensible place to volume-mount for persistence.
WORKDIR /app

EXPOSE 8000
# No --reload: that's a `make api` dev convenience, and reload here would
# mean re-importing on every filesystem event in a container that never
# gets edited in place.
CMD ["shamash-api"]
