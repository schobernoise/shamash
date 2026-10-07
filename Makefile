.PHONY: run install test test-packaging format rename venv dist publish publish-test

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

# Tokens come from ~/.local_bashrc: PYPI_TOKEN for pypi.org, PYPI_TEST_TOKEN
# for test.pypi.org -- separate sites, separate accounts, and each rejects the
# other's token with a 403. Handed to uv through its environment rather than
# --token, so the value is in neither make's echo nor the process list.
publish: dist
	@test -n "$$PYPI_TOKEN" || { echo "PYPI_TOKEN is not set; source ~/.local_bashrc" >&2; exit 1; }
	UV_PUBLISH_TOKEN="$$PYPI_TOKEN" uv publish

publish-test: dist
	@test -n "$$PYPI_TEST_TOKEN" || { echo "PYPI_TEST_TOKEN is not set; source ~/.local_bashrc" >&2; exit 1; }
	UV_PUBLISH_TOKEN="$$PYPI_TEST_TOKEN" uv publish --publish-url https://test.pypi.org/legacy/
