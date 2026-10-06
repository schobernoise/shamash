.PHONY: install dev build gen

install:
	npm install

# Vite proxies /v1, /healthz and /openapi.json to SHAMASH_API_URL (default
# http://127.0.0.1:8000), so the browser only ever talks to :5173 and CORS
# stays out of the development loop. Run shamash-server's `make run` first.
dev:
	npm run dev

build:
	npm run build

# Regenerate the typed client against a running server: the entity schema is
# derived from the engine's models at request time and exists nowhere else --
# /openapi.json describes the envelope but, by design, not one entity field.
gen:
	npm run gen
