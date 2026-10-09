FROM python:3.12-slim AS build

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src

RUN python -m venv /venv \
    && /venv/bin/pip install --no-cache-dir --upgrade pip \
    && /venv/bin/pip install --no-cache-dir .

FROM python:3.12-slim AS runtime
COPY --from=build /venv /venv
ENV PATH="/venv/bin:${PATH}"
ENV SHAMASH_API_HOST=0.0.0.0
WORKDIR /app

EXPOSE 8000
CMD ["shamash-server"]
