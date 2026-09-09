.PHONY: run api install test test-packaging format rename venv ui ui-install ui-build ui-gen

run:
	venv/bin/python -m shamash -p

# Through the console script, not `python -m uvicorn`: serve() is what reads
# SHAMASH_API_HOST/PORT out of Settings, so calling uvicorn directly would
# quietly ignore both and always listen on :8000.
api:
	venv/bin/shamash-api --reload

install:
	venv/bin/python -m pip install -e ".[dev]"

# Loads the real seed world and asserts what comes out -- the checks the
# docs already describe in prose, run instead of retyped into a shell.
test:
	venv/bin/python -m unittest discover -s tests -t .

# Kept out of `test` because a wheel build is ~15s and the suite belongs in
# the edit loop. Run it before cutting a release.
test-packaging:
	./scripts/test_packaging.sh

# $(wildcard tests) expands to nothing while there is no test suite, so this
# works either way instead of failing on a directory that isn't there.
format:
	venv/bin/python -m black src $(wildcard tests)

rename:
	./scripts/module_rename.sh $(OLD) $(NEW)

venv:
	uv venv --python 3.13 venv
	uv pip install -r requirements.txt

# notebook:
# 	venv/bin/marimo edit notebooks/orbital_mechanics.py

# --------------------------------------------------------------------- ui

ui-install:
	cd frontend && npm install

# Vite proxies /v1 and /healthz to the API, so the browser only ever talks to
# :5173 and CORS stays out of the development loop entirely. Run `make api` in
# another shell.
ui:
	cd frontend && npm run dev

ui-build:
	cd frontend && npm run build

# Regenerate the typed client. Needs a running API (`make api`): the entity
# schema is derived from the models at request time and exists nowhere else --
# /openapi.json describes the envelope but, by design, not one entity field.
ui-gen:
	cd frontend && npm run gen
