.PHONY: venv install run test format

venv:
	uv venv --python 3.14 venv

install:
	uv pip install --python venv/bin/python -e ../shamash-core
	uv pip install --python venv/bin/python -e ".[dev]"

run:
	venv/bin/shamash-server --reload

test:
	venv/bin/python -m unittest discover -s tests -t .

format:
	venv/bin/python -m black src tests
