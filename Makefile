.PHONY: run install format test rename venv

run:
	venv/bin/python -m mushkhushshu -p

install:
	venv/bin/python -m pip install -e ".[dev]"

format:
	venv/bin/black src tests

rename:
	./scripts/module_rename.sh $(OLD) $(NEW)

venv:
	uv venv --python 3.13 venv
	uv pip install -r requirements.txt

# notebook:
# 	venv/bin/marimo edit notebooks/orbital_mechanics.py
