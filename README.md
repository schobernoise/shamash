# shamash-server

The [shamash-core](https://codeberg.org/schobernoise/shamash-core) worldbuilding engine over HTTP: post a world, get it back with every property computed. [shamash-web](https://codeberg.org/schobernoise/shamash-web) is the frontend that talks to it.

Stateless for now — nothing is stored between requests. Persistent worlds on PostgreSQL are next.

## Running it

```bash
docker compose up --build
curl localhost:8000/healthz
curl -H 'Accept: application/yaml' localhost:8000/v1/world/default
```

`http://localhost:8000/docs` is the interactive OpenAPI schema.

Configuration is environment only:

| Variable | Default | |
| --- | --- | --- |
| `SHAMASH_API_HOST` | `127.0.0.1` (`0.0.0.0` in the image) | bind address |
| `SHAMASH_API_PORT` | `8000` | port |
| `SHAMASH_CORS_ORIGINS` | the Vite dev server | comma-separated browser origins |
| `SHAMASH_CONFIG_PATH` | `config.yml` | where `PUT /v1/settings` persists |

## Routes

| | |
| --- | --- |
| `POST /v1/world:compute` | world in, computed world out — the CLI's `-w` over HTTP |
| `GET /v1/world/default` | the packaged seed world (our solar system), computed |
| `POST /v1/world:create-orbit` | world in, one orbit added, world out |
| `POST /v1/world:crs` | world in, a WKT2 coordinate reference system for one body's surface out |
| `GET /v1/schema/entities` | every field and computed property per entity type, with units and descriptions |
| `GET /v1/schema/config` | the same for the simulation settings |
| `GET`/`PUT /v1/settings` | read and persist the simulation settings |
| `GET /v1/docs/properties/<Type>/<name>.md` | the long-form doc page for a property |
| `GET /healthz` | liveness, with this server's and the engine's version |

JSON by default in both directions; send or accept `application/yaml` to work with world files directly. A YAML response is byte-identical to `shamash -p`, and a JSON one to `shamash -f json -p`. `?diagnostics=true` adds an `_unavailable` map per entity naming every property that could not be computed and why.

`world:crs` takes `entity_id`, `projection` (`geographic`, `equirectangular`, `north-polar`, `south-polar`, `sinusoidal`, `mollweide`, `transverse-mercator`) and `central_meridian` as query parameters. It answers with `{entity_id, projection, central_meridian, wkt}`, or with the bare WKT for `Accept: text/plain` — the same bytes `shamash crs` prints:

```bash
curl -H 'Accept: text/plain' -H 'Content-Type: application/yaml' \
     --data-binary @world.yml \
     'localhost:8000/v1/world:crs?entity_id=earth&projection=mollweide' > earth.wkt
```

Every error comes back in one shape — `{"error": {"message", "code", "category", "status", "details"}}` — with 422 for anything wrong with the submitted world and 500 for anything wrong with us.

## Development

```bash
make venv
make install    # shamash-core editable from ../shamash-core, then this package
make run        # :8000, with --reload
make test
```

The engine is pinned to one exact `shamash-core` version: the API's schema is the engine's, so changing it is a deliberate commit here.
