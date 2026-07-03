# Python Module Template

Minimal `src/`-layout template for new Python packages.

## Layout

- `src/my_package/`: importable application package
- `src/my_package/cli.py`: runtime entrypoint
- `tests/`: smoke tests for import and CLI behavior

## Usage

```bash
python -m pip install -e ".[dev]"
python -m my_package
```

## Notes

- Keep `my_package.__init__` import side-effect free.
- Run package code through `my_package.cli:main` or `python -m my_package`.
- Use `pyproject.toml` as the source of truth for package metadata.
