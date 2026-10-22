.PHONY: venv run dist release-assets

venv:
	uv venv --python 3.14 venv
	uv pip install --python venv/bin/python -e ../../naturedynamics -e ../orogen -e ../core -e ".[build]"

run:
	venv/bin/python -m shamash_gui.app $(DIR)

dist:
	packaging/build-linux.sh

release-assets:
	venv/bin/python packaging/release_assets.py
