FROM node:24-slim AS web
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /desktop
COPY desktop/package.json desktop/package-lock.json ./
RUN npm ci --ignore-scripts
COPY desktop ./
COPY docs /docs
COPY docs-site /docs-site
COPY site/robots.txt /site/robots.txt
RUN npm run build

FROM python:3.12-slim AS build

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY server/pyproject.toml server/README.md ./
COPY server/src ./src

RUN python -m venv /venv \
    && /venv/bin/pip install --no-cache-dir --upgrade pip \
    && /venv/bin/pip install --no-cache-dir .

FROM python:3.12-slim AS runtime
COPY --from=build /venv /venv
COPY --from=web /desktop/dist/browser /srv/web
ENV PATH="/venv/bin:${PATH}"
ENV SHAMASH_API_HOST=0.0.0.0
ENV SHAMASH_WEB_ROOT=/srv/web
WORKDIR /app

EXPOSE 8000
CMD ["shamash-server"]
