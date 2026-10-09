import dataclasses
from functools import cached_property


class AutoReprMixin:
    def iter_computed_properties(self):
        seen = set()
        for klass in type(self).__mro__:
            for name, attr in vars(klass).items():
                if name in seen:
                    continue
                if isinstance(attr, (property, cached_property)):
                    seen.add(name)
                    try:
                        yield name, getattr(self, name), None
                    except Exception as exc:
                        yield name, None, exc

    def __repr__(self) -> str:
        parts = []

        if dataclasses.is_dataclass(self):
            parts += [
                f"{f.name}={getattr(self, f.name)!r}" for f in dataclasses.fields(self)
            ]

        for name, value, error in self.iter_computed_properties():
            rendered = f"<error: {error}>" if error is not None else repr(value)
            parts.append(f"{name}={rendered}")

        return f"{type(self).__name__}({', '.join(parts)})"
