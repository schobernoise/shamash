.PHONY: run install format test rename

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
