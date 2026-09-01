"""Content negotiation: JSON and YAML as two renderings of one mapping.

The world is a mapping either way. `Worldloader.load_data` takes one and
`Worldloader.to_dict` returns one, so this module only has to decide *which
notation* a given request speaks, in each direction, and never has to know
what a world is.

JSON is the default in both directions — it is what a browser frontend
wants and what `Accept: */*` gets. YAML is offered because a world file on
disk already is YAML, so `--data-binary @default.yml` works without a
conversion step, and because a YAML response is byte-identical to
`shamash -p`.

The two directions are deliberately asymmetric. An **unreadable request**
is a hard failure (415), because guessing at a body we were told is
something else would compute the wrong world silently. An **unmatchable
`Accept`** is not: it falls back to JSON rather than raising 406, since the
common cause is a client that never thought about it, and a body it did not
ask for beats no body at all.
"""

from __future__ import annotations

import json
import math
from typing import Any, Dict

import yaml

import shamash as sh

JSON = "application/json"
YAML = "application/yaml"

#: Everything seen in the wild for YAML. There is one registered type
#: (application/yaml, RFC 9512, 2023) and a long tail of pre-registration
#: spellings that tools still emit; accepting all of them costs nothing.
_YAML_TYPES = frozenset(
    {
        "application/yaml",
        "application/x-yaml",
        "text/yaml",
        "text/x-yaml",
        "text/vnd.yaml",
    }
)
_JSON_TYPES = frozenset({"application/json", "text/json"})

SUPPORTED = sorted(_JSON_TYPES | _YAML_TYPES)


def _bare(media_type: str) -> str:
    """A media type without its parameters: 'application/json; charset=utf-8'."""
    return media_type.split(";", 1)[0].strip().lower()


def media_type_in(content_type: str | None) -> str:
    """The notation a request body is written in: JSON or YAML.

    A missing Content-Type means JSON — the same assumption every HTTP
    client makes when it serializes a dict for you. Anything else we cannot
    decode raises, rather than being guessed at.
    """
    if not content_type:
        return JSON
    bare = _bare(content_type)
    if bare in _YAML_TYPES:
        return YAML
    if bare in _JSON_TYPES or bare == "*/*":
        return JSON
    raise sh.api.errors.UnsupportedMediaTypeError(bare, SUPPORTED)


def media_type_out(accept: str | None) -> str:
    """The notation to answer in. JSON unless YAML is explicitly preferred.

    Deliberately cruder than RFC 9110 content negotiation: q-values are
    ignored and the first recognised type wins. With exactly two options
    and no compression or language dimension, a full negotiator would be
    more code than the thing it decides.
    """
    for candidate in (accept or "").split(","):
        bare = _bare(candidate)
        if bare in _YAML_TYPES:
            return YAML
        if bare in _JSON_TYPES:
            return JSON
    return JSON


def parse(body: bytes, media_type: str) -> Dict[str, Any]:
    """Decode a request body into the mapping `load_data` expects.

    Failures arrive as `MalformedWorldError`, the same class
    `Worldloader.loads` raises for unparseable YAML, so a broken body is
    classified by the error table like everything else instead of escaping
    as a bare `JSONDecodeError` and becoming a 500.
    """
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise sh.core.exceptions.MalformedWorldError(
            "not decodable as UTF-8", where="payload"
        ) from exc
    if media_type == YAML:
        try:
            return yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise sh.core.exceptions.MalformedWorldError(
                "not parseable as YAML ({})".format(exc.__class__.__name__),
                where="payload",
            ) from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise sh.core.exceptions.MalformedWorldError(
            "not parseable as JSON ({}: line {} column {})".format(
                exc.msg, exc.lineno, exc.colno
            ),
            where="payload",
        ) from exc


def _json_safe(value: Any) -> Any:
    """Replace non-finite floats with None, recursively.

    `json.dumps` writes bare `NaN` and `Infinity`, which are not JSON and
    which `JSON.parse` rejects outright — so a single unbounded property
    would hand the frontend a body it cannot read at all. YAML has `.nan`
    and `.inf` and round-trips them fine, which is exactly why the CLI has
    never noticed. This is therefore applied on the JSON path only, and
    never in the loader: `null` is the honest rendering of "no value here"
    for a client, but it would be a silent data change on the way in.
    """
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def render(data: Dict[str, Any], media_type: str) -> str:
    """Render a mapping in the negotiated notation.

    The YAML branch goes through `Worldloader.render` rather than calling
    `yaml.safe_dump` with its own options, so a YAML response and
    `shamash -p` cannot drift apart.

    `allow_nan=False` on the JSON branch is an assertion, not a setting:
    `_json_safe` has just removed every non-finite, so if one survives, a
    500 is better than a 200 carrying a body no JSON parser will accept.
    """
    if media_type == YAML:
        return sh.services.Worldloader.render(data)
    return json.dumps(_json_safe(data), ensure_ascii=False, allow_nan=False)
