import dataclasses
from functools import cached_property


class AutoReprMixin:
    """Adds a __repr__ that includes both dataclass fields and properties.

    Properties that raise (e.g. documented NotImplementedError stubs, or
    a ZeroDivisionError from a not-yet-populated `position`) render as
    `<error: ...>` instead of propagating and breaking repr()/pprint().
    """

    def iter_computed_properties(self):
        """Yield (name, value, error) for every @property/cached_property
        across the MRO, walked once each (subclass overrides win).

        error is None if the property computed successfully (value holds
        the result), or the raised exception if it didn't (value is
        None) — e.g. a documented NotImplementedError stub, or a
        ZeroDivisionError from a not-yet-populated `position`. Shared by
        __repr__ and QWorldloader's YAML export so both walk properties
        the same way.
        """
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

        # Dataclass fields, in declaration order
        if dataclasses.is_dataclass(self):
            parts += [
                f"{f.name}={getattr(self, f.name)!r}" for f in dataclasses.fields(self)
            ]

        for name, value, error in self.iter_computed_properties():
            rendered = f"<error: {error}>" if error is not None else repr(value)
            parts.append(f"{name}={rendered}")

        return f"{type(self).__name__}({', '.join(parts)})"
