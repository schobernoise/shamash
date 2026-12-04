.PHONY: run install test test-packaging format rename venv dist publish publish-test docs

run:
	venv/bin/python -m shamash -p

install:
	venv/bin/python -m pip install -e ".[dev]"

test:
	venv/bin/python -m unittest discover -s tests -t .

docs:
	./scripts/copy_docs.sh

test-packaging:
	./scripts/test_packaging.sh

format:
	venv/bin/python -m black src $(wildcard tests)

rename:
	./scripts/module_rename.sh $(OLD) $(NEW)

venv:
	uv venv --seed --python 3.14 venv
	uv pip install --python venv/bin/python -r requirements.txt

dist:
	rm -rf dist
	./scripts/copy_docs.sh
	uv build

publish: dist
	@test -n "$$PYPI_TOKEN" || { echo "PYPI_TOKEN is not set; source ~/.local_bashrc" >&2; exit 1; }
	UV_PUBLISH_TOKEN="$$PYPI_TOKEN" uv publish

publish-test: dist
	@test -n "$$PYPI_TEST_TOKEN" || { echo "PYPI_TEST_TOKEN is not set; source ~/.local_bashrc" >&2; exit 1; }
	UV_PUBLISH_TOKEN="$$PYPI_TEST_TOKEN" uv publish --publish-url https://test.pypi.org/legacy/
