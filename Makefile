.PHONY: venv install run test format

# Same interpreter as shamash-core's venv; the image runs 3.12, which
# `requires-python` also allows. No --seed: every install here goes through uv.
venv:
	uv venv --python 3.14 venv

# shamash-core first, editable from the sibling checkout: the pin in
# pyproject.toml is then already satisfied and pip does not go to PyPI for it.
install:
	uv pip install --python venv/bin/python -e ../shamash-core
	uv pip install --python venv/bin/python -e ".[dev]"

# Through the console script, not `python -m uvicorn`: serve() is what reads
# SHAMASH_API_HOST/PORT, so calling uvicorn directly would quietly ignore both
# and always listen on :8000.
run:
	venv/bin/shamash-server --reload

test:
	venv/bin/python -m unittest discover -s tests -t .

format:
	venv/bin/python -m black src tests
