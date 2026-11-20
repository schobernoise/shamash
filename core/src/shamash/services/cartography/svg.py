from __future__ import annotations

import io
import os
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

SVG = "http://www.w3.org/2000/svg"
INKSCAPE = "http://www.inkscape.org/namespaces/inkscape"
SODIPODI = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
SHAMASH = "https://shamash.fabianschober.com/ns"
XLINK = "http://www.w3.org/1999/xlink"

for _prefix, _uri in (
    ("", SVG),
    ("inkscape", INKSCAPE),
    ("sodipodi", SODIPODI),
    ("shamash", SHAMASH),
    ("xlink", XLINK),
):
    ET.register_namespace(_prefix, _uri)

CHANNELS = ("height", "water", "night", "clouds")

REFERENCE_WIDTH = 10000


def _q(namespace: str, name: str) -> str:
    return "{%s}%s" % (namespace, name)


def _num(value: float) -> str:
    return "{:.3f}".format(value).rstrip("0").rstrip(".")


def document(width: int) -> ET.ElementTree:
    height = width // 2
    root = ET.Element(
        _q(SVG, "svg"),
        {
            "width": "{}px".format(width),
            "height": "{}px".format(height),
            "viewBox": "0 0 {} {}".format(width, height),
            _q(INKSCAPE, "export-filename"): "../map.png",
            _q(INKSCAPE, "export-xdpi"): "96",
            _q(INKSCAPE, "export-ydpi"): "96",
        },
    )
    ET.SubElement(
        root,
        _q(SVG, "g"),
        {
            "id": "surface",
            _q(INKSCAPE, "groupmode"): "layer",
            _q(INKSCAPE, "label"): "surface",
        },
    )
    return ET.ElementTree(root)


def owned_layer(layer_id: str, label: str) -> ET.Element:
    return ET.Element(
        _q(SVG, "g"),
        {
            "id": layer_id,
            _q(INKSCAPE, "groupmode"): "layer",
            _q(INKSCAPE, "label"): label,
            _q(SODIPODI, "insensitive"): "true",
            _q(SHAMASH, "owner"): "shamash",
        },
    )


def channel_layer(name: str) -> ET.Element:
    return ET.Element(
        _q(SVG, "g"),
        {
            "id": "channel-" + name,
            _q(INKSCAPE, "groupmode"): "layer",
            _q(INKSCAPE, "label"): name,
            _q(SHAMASH, "channel"): name,
            "style": "display:none",
        },
    )


def add_channels(tree: ET.ElementTree) -> list:
    root = tree.getroot()
    present = {g.get(_q(SHAMASH, "channel")) for g in root}
    missing = [name for name in CHANNELS if name not in present]
    owned = [i for i, g in enumerate(root) if g.get(_q(SHAMASH, "owner")) == "shamash"]
    index = owned[0] if owned else len(root)
    for offset, name in enumerate(missing):
        root.insert(index + offset, channel_layer(name))
    return missing


def user_layer(layer_id: str, label: str, hidden: bool = False) -> ET.Element:
    layer = ET.Element(
        _q(SVG, "g"),
        {
            "id": layer_id,
            _q(INKSCAPE, "groupmode"): "layer",
            _q(INKSCAPE, "label"): label,
        },
    )
    if hidden:
        layer.set("style", "display:none")
    return layer


def image(layer: ET.Element, image_id: str, href: str, width: int) -> None:
    ET.SubElement(
        layer,
        _q(SVG, "image"),
        {
            "id": image_id,
            _q(XLINK, "href"): href,
            "x": "0",
            "y": "0",
            "width": str(width),
            "height": str(width // 2),
            "preserveAspectRatio": "none",
        },
    )


def channel(tree: ET.ElementTree, name: str) -> ET.Element | None:
    for layer in tree.getroot():
        if layer.get(_q(SHAMASH, "channel")) == name:
            return layer
    return None


def put_image(layer: ET.Element, image_id: str, href: str, width: int) -> None:
    for old in [child for child in layer if child.get("id") == image_id]:
        layer.remove(old)
    image(layer, image_id, href, width)
    placed = layer[-1]
    layer.remove(placed)
    layer.insert(0, placed)


def degree_path(layer: ET.Element, path_id: str, d: str, width: int, style: str):
    scaled = ET.SubElement(
        layer, _q(SVG, "g"), {"transform": "scale({})".format(_num(width / 360))}
    )
    ET.SubElement(scaled, _q(SVG, "path"), {"id": path_id, "d": d, "style": style})


def polygon_path(polygons) -> str:
    return " ".join(
        "M"
        + " L".join(
            "{},{}".format(_num(lon + 180), _num(90 - lat)) for lon, lat in ring
        )
        + " Z"
        for polygon in polygons
        for ring in polygon
    )


def circle_path(circles) -> str:
    return " ".join(
        "M{},{} a{r},{r} 0 1,0 {d},0 a{r},{r} 0 1,0 -{d},0 Z".format(
            _num(lon + 180 - radius), _num(90 - lat), r=_num(radius), d=_num(2 * radius)
        )
        for lon, lat, radius in circles
    )


def line_path(lines) -> str:
    return " ".join(
        "M"
        + " L".join(
            "{},{}".format(_num(lon + 180), _num(90 - lat)) for lon, lat in line
        )
        for line in lines
    )


def lines(
    layer: ET.Element, d: str, stroke: str, width: float, dash: tuple = ()
) -> None:
    style = "fill:none;stroke:{};stroke-width:{}".format(stroke, _num(width))
    if dash:
        style += ";stroke-dasharray:" + ",".join(map(_num, dash))
    ET.SubElement(
        layer,
        _q(SVG, "path"),
        {"id": "{}-lines".format(layer.get("id")), "d": d, "style": style},
    )


def meridians(longitudes, width: int) -> str:
    height = width // 2
    return " ".join(
        "M{},0V{}".format(_num((lon + 180) / 360 * width), height) for lon in longitudes
    )


def parallels(latitudes, width: int) -> str:
    height = width // 2
    return " ".join(
        "M0,{}H{}".format(_num((90 - lat) / 180 * height), width) for lat in latitudes
    )


def track(points, width: int) -> str:
    height = width // 2
    parts, previous = [], None
    for lat, lon in points:
        jump = previous is None or abs(lon - previous) > 180
        parts.append(
            "%s%.1f,%.1f"
            % (
                "M" if jump else "L",
                (lon + 180) / 360 * width,
                (90 - lat) / 180 * height,
            )
        )
        previous = lon
    return " ".join(parts)


def base_layer(layer_id: str, label: str) -> ET.Element:
    layer = owned_layer(layer_id, label)
    layer.set(_q(SHAMASH, "base"), "true")
    return layer


def generated_layers(tree: ET.ElementTree) -> list:
    return [
        g.get("id")
        for g in tree.getroot()
        if (g.get(_q(SHAMASH, "owner")) == "shamash" and not g.get(_q(SHAMASH, "base")))
        or g.get(_q(SHAMASH, "channel"))
    ]


def read(path: Path) -> ET.ElementTree:
    for _, (prefix, uri) in ET.iterparse(path, events=("start-ns",)):
        if not re.fullmatch(r"ns\d+", prefix) and not (prefix == "svg" and uri == SVG):
            ET.register_namespace(prefix, uri)
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    return ET.parse(path, parser=parser)


def put_layer(tree: ET.ElementTree, layer: ET.Element, index: int | None = None) -> None:
    root = tree.getroot()
    for position, old in enumerate(root):
        if old.get("id") == layer.get("id"):
            styles = {e.get("id"): e.get("style") for e in old.iter()}
            for new in layer.iter(_q(SVG, "g")):
                if style := styles.get(new.get("id")):
                    new.set("style", style)
            root[position] = layer
            return
    if index is None:
        root.append(layer)
    else:
        root.insert(index, layer)


def link_one_folder_up(tree: ET.ElementTree) -> None:
    for element in tree.iter():
        for name in (_q(XLINK, "href"), _q(INKSCAPE, "export-filename")):
            target = element.get(name)
            if target and not re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:|[/\\#]", target):
                element.set(name, "../" + target)


def write(tree: ET.ElementTree, path: Path, backup: Path | None = None) -> bool:
    buffer = io.BytesIO()
    tree.write(buffer, encoding="utf-8", xml_declaration=True)
    text = buffer.getvalue()
    if path.is_file() and path.read_bytes() == text:
        return False
    if backup is not None and path.is_file():
        shutil.copy2(path, backup)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(text)
    os.replace(temporary, path)
    return True
