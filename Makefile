.PHONY: run install format test rename venv notebook

run:
	python -m src.qworldcreator

install:
	python -m pip install -e ".[dev]"

format:
	black src tests

test:
	python -m unittest discover -s tests

rename:
	./scripts/module_rename.sh $(OLD) $(NEW)

# omniastro requires Python >=3.12, so the notebook venv stays separate
# from whatever interpreter runs the rest of the package.
venv:
	uv venv --python 3.13 venv
	uv pip install --python venv/bin/python -e ".[notebooks]"

notebook:
	venv/bin/marimo edit notebooks/orbital_mechanics.py
