# Star.mass_loss_rate

How much mass the star's wind carries away, in kg/s. Sol ≈ 1.26×10⁹ kg/s.

Optional, like a planet's core fields — a star with no wind data is still
a perfectly good star, and only `Planet.magnetic_moment`'s magnetopause
chain (via `Magnetosphere`) needs this. Left unset, any property that
needs it raises `MissingModelDataError` naming exactly what's missing,
rather than failing on `None`.

**Watch the exponent format**: `1.26e9` in a hand-edited YAML file parses
as the *string* `"1.26e9"`, not a number — write `1.26e+9` with an
explicit sign. This has already bitten this project's own seed world once.
