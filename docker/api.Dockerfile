# syntax=docker/dockerfile:1
#
# `naturedynamics` is declared in pyproject.toml as a private git+ssh
# dependency (dev.fs.or.at). Fetching it here needs the same SSH access a
# developer already needs for `make install` / `uv pip install -e
# ../naturedynamics` locally -- forwarded via a BuildKit SSH mount rather
# than baked into the image or a deploy key committed anywhere. Build with
# an ssh-agent running and `build.ssh: [default]` set on this service in
# docker-compose.yml (Compose forwards the agent automatically), or
# `docker build --ssh default` if building this file standalone.

FROM python:3.12-slim AS build

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential git openssh-client \
    && rm -rf /var/lib/apt/lists/*
RUN mkdir -p -m 0700 /root/.ssh \
    && ssh-keyscan -p 2222 dev.fs.or.at >> /root/.ssh/known_hosts 2>/dev/null

WORKDIR /app
# Only what `pip install .` needs to resolve and build the package --
# nothing here changes on an ordinary edit, so this layer stays cached.
COPY pyproject.toml README.md ./
COPY src ./src

RUN --mount=type=ssh python -m venv /venv \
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
