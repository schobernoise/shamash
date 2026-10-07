.PHONY: run install test test-packaging format rename venv dist publish

run:
	venv/bin/python -m shamash -p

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

# --seed puts pip in the venv: uv's venvs have none by default, and
# `make install` runs `venv/bin/python -m pip`.
venv:
	uv venv --seed --python 3.14 venv
	uv pip install --python venv/bin/python -r requirements.txt

# Emptied first: uv build adds to dist/ and uv publish uploads all of it,
# so a wheel left from the last release would go up again.
dist:
	rm -rf dist
	uv build

# Reads UV_PUBLISH_TOKEN from the environment. TestPyPI first:
#     make publish PUBLISH_URL=https://test.pypi.org/legacy/
PUBLISH_URL ?= https://upload.pypi.org/legacy/
publish: dist
	uv publish --publish-url $(PUBLISH_URL)
