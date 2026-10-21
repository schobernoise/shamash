from __future__ import annotations

import json
from typing import Any, Dict

import yaml

import shamash as sh
import shamash_server as srv

JSON = "application/json"
YAML = "application/yaml"
TEXT = "text/plain"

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
    return media_type.split(";", 1)[0].strip().lower()


def media_type_in(content_type: str | None) -> str:
    if not content_type:
        return JSON
    bare = _bare(content_type)
    if bare in _YAML_TYPES:
        return YAML
    if bare in _JSON_TYPES or bare == "*/*":
        return JSON
    raise srv.errors.UnsupportedMediaTypeError(bare, SUPPORTED)


def media_type_out(accept: str | None, plain_text: bool = False) -> str:
    for candidate in (accept or "").split(","):
        bare = _bare(candidate)
        if plain_text and bare == TEXT:
            return TEXT
        if bare in _YAML_TYPES:
            return YAML
        if bare in _JSON_TYPES:
            return JSON
    return JSON


def parse(body: bytes, media_type: str) -> Dict[str, Any]:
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


def render(data: Dict[str, Any], media_type: str) -> str:
    return sh.services.formats.render(data, "yaml" if media_type == YAML else "json")
