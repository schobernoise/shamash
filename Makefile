.PHONY: run api install format rename venv

run:
	venv/bin/python -m shamash -p

# Through the console script, not `python -m uvicorn`: serve() is what reads
# SHAMASH_API_HOST/PORT out of Settings, so calling uvicorn directly would
# quietly ignore both and always listen on :8000.
api:
	venv/bin/shamash-api --reload

install:
	venv/bin/python -m pip install -e ".[dev]"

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
