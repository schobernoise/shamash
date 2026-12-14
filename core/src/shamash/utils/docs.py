import dataclasses
import re
import sys
from pathlib import Path

import shamash as sh


def properties_directory() -> Path:
    package = Path(sh.__file__).resolve().parent
    checkout = package.parents[1]
    if not getattr(sys, "frozen", False) and (checkout / "pyproject.toml").is_file():
        pages = checkout.parent / "docs" / "development" / "definitions" / "properties"
        if pages.is_dir():
            return pages
    return package / "docs" / "properties"


def class_prefix(type_name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "-", type_name).lower()


def field_page(type_name: str, field: dataclasses.Field) -> str:
    return sh.utils.decorators.field_docs(field) or f"{type_name}/{class_prefix(type_name)}-{field.name}"


def property_page(cls, type_name: str, name: str) -> str:
    return sh.utils.decorators.property_docs(cls, name) or f"{type_name}/{class_prefix(type_name)}-{name}"


def setting_page(name: str) -> str:
    return f"Settings/setting-{name}"


def cite(source: dict) -> str:
    title = f", *{source['title']}*" if source["title"] else ""
    name = f"{source['authors']} ({source['year']}){title}"
    return f"[{name}]({source['link']})" if source["link"] else name


def _range(field: dataclasses.Field) -> str:
    choices = sh.utils.field_choices(field)
    if choices:
        return "; ".join(f"{value}: {label}" for value, label in choices)
    span = sh.utils.field_span(field)
    return f"{span[0]} – {span[1]}" if span else ""


def layer_page(section: str) -> str:
    placement = sh.services.cartography.SECTIONS[section]
    rows = [
        f"| {f.name} | {f.default} | {f.metadata.get(sh.utils.decorators.STORED_UNIT_KEY) or ''} | {_range(f)} | {sh.utils.field_description(f) or ''} |"
        for f in dataclasses.fields(placement)
    ]
    sources = sh.services.cartography.SECTION_SOURCES.get(section, ())
    return "\n".join(
        [
            f"# {section.capitalize()}",
            "",
            f"The settings of the {section} layer, kept per body in its map.yml.",
            "",
            "| setting | default | unit | range | what it does |",
            "|---|---|---|---|---|",
            *rows,
            "",
            "## Sources",
            "",
            *([f"- {cite(s)}" for s in sources] or ["None recorded."]),
            "",
        ]
    )


def sources_page() -> str:
    lines = [
        "# Sources",
        "",
        "Where shamash's formulas come from, as recorded in its code.",
        "",
        "## The world (Σ)",
        "",
    ]
    for type_name, entity in sh.utils.describe_entities()["entities"].items():
        cited: dict[str, tuple[dict, list[str]]] = {}
        for computed in entity["computed"]:
            for source in computed["sources"]:
                cited.setdefault(source["link"] or source["authors"], (source, []))[
                    1
                ].append(computed["name"])
        if cited:
            lines += [
                f"### {type_name}",
                "",
                *[f"- {cite(s)}: {', '.join(names)}" for s, names in cited.values()],
                "",
            ]
    lines += ["## The maps (φ)", ""]
    for section, sources in sh.services.cartography.SECTION_SOURCES.items():
        lines += [
            f"### {section.capitalize()}",
            "",
            *[f"- {cite(s)}" for s in sources],
            "",
        ]
    return "\n".join(lines)
