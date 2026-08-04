import dataclasses
from functools import cached_property


class AutoReprMixin:
    """Adds a __repr__ that includes both dataclass fields and properties."""

    def __repr__(self) -> str:
        cls = type(self)
        parts = []

        # Dataclass fields, in declaration order
        if dataclasses.is_dataclass(self):
            parts += [
                f"{f.name}={getattr(self, f.name)!r}" for f in dataclasses.fields(self)
            ]

        # Properties (including cached_property), walking the MRO for inherited ones
        seen = set()
        for klass in cls.__mro__:
            for name, value in vars(klass).items():
                if name in seen:
                    continue
                if isinstance(value, (property, cached_property)):
                    seen.add(name)
                    parts.append(f"{name}={getattr(self, name)!r}")

        return f"{cls.__name__}({', '.join(parts)})"
