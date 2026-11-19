.PHONY: venv install run db test format web-install web-dev web-build gen

venv:
	uv venv --python 3.14 venv

install:
	uv pip install --python venv/bin/python -e ../core
	uv pip install --python venv/bin/python -e ".[dev]"

run:
	venv/bin/shamash-server --reload

db:
	docker container inspect shamash-db >/dev/null 2>&1 && docker start shamash-db || \
	docker run -d --name shamash-db -p 127.0.0.1:5432:5432 \
		-e POSTGRES_USER=shamash -e POSTGRES_DB=shamash -e POSTGRES_HOST_AUTH_METHOD=trust \
		-v shamash-db:/var/lib/postgresql postgres:18

test:
	venv/bin/python -m unittest discover -s tests -t .

format:
	venv/bin/python -m black src tests

web-install:
	npm --prefix ../desktop install

web-dev:
	npm --prefix ../desktop run dev

web-build:
	npm --prefix ../desktop run build

gen:
	npm --prefix ../desktop run gen
