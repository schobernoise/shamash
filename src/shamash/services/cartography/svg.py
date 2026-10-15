"""Inkscape SVG documents with layers shamash owns, and nothing about worlds.

A layer is a `<g inkscape:groupmode="layer">`. The ones shamash draws carry
`shamash:owner="shamash"` and are locked (`sodipodi:insensitive`), so they
can be replaced wholesale while every other layer, guide and definition in
the file is left exactly as Inkscape wrote it.

ElementTree only keeps a file's namespace prefixes if they are registered
before it writes; otherwise `inkscape:` comes back as `ns0:`. `read`
therefore registers every prefix the file declares. Registration is
module-global state in ElementTree, which is harmless while one process
edits one kind of file.
"""

from __future__ import annotations

import os
import re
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

#: Layers shamash creates for you to paint in, bottom to top, each exported
#: to a PNG of its own and read by Blender: elevation as grey, lakes, city
#: lights and clouds by what is painted (their alpha).
CHANNELS = ("height", "water", "night", "clouds")

#: Stroke widths are given for a 10000 px map and scaled with the width,
#: so a 4096 px moon template reads the same as its planet's.
REFERENCE_WIDTH = 10000


def _q(namespace: str, name: str) -> str:
    return "{%s}%s" % (namespace, name)


def _num(value: float) -> str:
    """A coordinate to a thousandth of a pixel, without trailing zeros."""
    return "{:.3f}".format(value).rstrip("0").rstrip(".")


def document(width: int) -> ET.ElementTree:
    """An empty equirectangular page, width x width/2 px, plus one unlocked
    layer to paint on.

    Inkscape's export defaults to 96 DPI, at which a px is a pixel, so a
    plain File > Export writes exactly `width` pixels to `map.png` beside
    the SVG.
    """
    height = width // 2
    root = ET.Element(
        _q(SVG, "svg"),
        {
            "width": "{}px".format(width),
            "height": "{}px".format(height),
            "viewBox": "0 0 {} {}".format(width, height),
            _q(INKSCAPE, "export-filename"): "map.png",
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
    """A locked layer shamash may replace."""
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
    """An unlocked, hidden layer for one channel. shamash finds it again by
    `shamash:channel` and never touches what is painted in it."""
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
    """Add the channel layers a document lacks, below shamash's own layers so
    the grid stays on top. Returns the names added."""
    root = tree.getroot()
    present = {g.get(_q(SHAMASH, "channel")) for g in root}
    missing = [name for name in CHANNELS if name not in present]
    owned = [i for i, g in enumerate(root) if g.get(_q(SHAMASH, "owner")) == "shamash"]
    index = owned[0] if owned else len(root)
    for offset, name in enumerate(missing):
        root.insert(index + offset, channel_layer(name))
    return missing


def user_layer(layer_id: str, label: str, hidden: bool = False) -> ET.Element:
    """An unlocked layer that is yours: shamash never replaces it."""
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
    """A raster linked, not embedded, covering the whole page: the SVG
    stays small and Inkscape reads the file where it lies."""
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
    """The top-level channel layer of that name, or None."""
    for layer in tree.getroot():
        if layer.get(_q(SHAMASH, "channel")) == name:
            return layer
    return None


def put_image(layer: ET.Element, image_id: str, href: str, width: int) -> None:
    """A page-sized linked image as the bottom of a layer, below whatever is
    drawn in it, replacing the image of that id if there is one."""
    for old in [child for child in layer if child.get("id") == image_id]:
        layer.remove(old)
    image(layer, image_id, href, width)
    placed = layer[-1]
    layer.remove(placed)
    layer.insert(0, placed)


def degree_path(layer: ET.Element, path_id: str, d: str, width: int, style: str):
    """Path data drawn in degrees (x = lon + 180, y = 90 - lat), scaled to
    the page, so one drawing serves a template of any width."""
    scaled = ET.SubElement(
        layer, _q(SVG, "g"), {"transform": "scale({})".format(_num(width / 360))}
    )
    ET.SubElement(scaled, _q(SVG, "path"), {"id": path_id, "d": d, "style": style})


def polygon_path(polygons) -> str:
    """Path data in degrees (see degree_path) for polygons given as lists
    of rings of (lon, lat) points, GeoJSON's order; each ring closed."""
    return " ".join(
        "M"
        + " L".join(
            "{},{}".format(_num(lon + 180), _num(90 - lat)) for lon, lat in ring
        )
        + " Z"
        for polygon in polygons
        for ring in polygon
    )


def lines(
    layer: ET.Element, d: str, stroke: str, width: float, dash: tuple = ()
) -> None:
    """One `<path>` holding every line of a sublayer: cheap for Inkscape at
    any grid density, where one element per line is not."""
    style = "fill:none;stroke:{};stroke-width:{}".format(stroke, _num(width))
    if dash:
        style += ";stroke-dasharray:" + ",".join(map(_num, dash))
    ET.SubElement(
        layer,
        _q(SVG, "path"),
        {"id": "{}-lines".format(layer.get("id")), "d": d, "style": style},
    )


def meridians(longitudes, width: int) -> str:
    """Path data for vertical lines at each longitude (degrees, -180..180)."""
    height = width // 2
    return " ".join(
        "M{},0V{}".format(_num((lon + 180) / 360 * width), height) for lon in longitudes
    )


def parallels(latitudes, width: int) -> str:
    """Path data for horizontal lines at each latitude (degrees, -90..90)."""
    height = width // 2
    return " ".join(
        "M0,{}H{}".format(_num((90 - lat) / 180 * height), width) for lat in latitudes
    )


def track(points, width: int) -> str:
    """Path data through (lat, lon) points in degrees, to a tenth of a pixel,
    broken where it wraps across the antimeridian rather than drawn back
    across the whole map."""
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


def generated_layers(tree: ET.ElementTree) -> list:
    """Ids of the top-level layers that are not part of the colour map:
    shamash's own and the channels."""
    return [
        g.get("id")
        for g in tree.getroot()
        if g.get(_q(SHAMASH, "owner")) == "shamash" or g.get(_q(SHAMASH, "channel"))
    ]


def read(path: Path) -> ET.ElementTree:
    """Parse an SVG keeping its comments, processing instructions and prefixes."""
    for _, (prefix, uri) in ET.iterparse(path, events=("start-ns",)):
        # ns0, ns1, ... are ElementTree's own inventions and may not be
        # registered; a redundant `xmlns:svg` would steal the default.
        if not re.fullmatch(r"ns\d+", prefix) and not (prefix == "svg" and uri == SVG):
            ET.register_namespace(prefix, uri)
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    return ET.parse(path, parser=parser)


def put_layer(tree: ET.ElementTree, layer: ET.Element) -> None:
    """Replace the top-level layer with this one's id, or add it on top.

    It keeps its place in the stack, and every owned (sub)layer keeps its
    `style` -- that is where Inkscape records a hidden layer, and
    regenerating a grid should not unhide what someone hid.
    """
    root = tree.getroot()
    for index, old in enumerate(root):
        if old.get("id") == layer.get("id"):
            styles = {e.get("id"): e.get("style") for e in old.iter()}
            for new in layer.iter(_q(SVG, "g")):
                if style := styles.get(new.get("id")):
                    new.set("style", style)
            root[index] = layer
            return
    root.append(layer)


def write(tree: ET.ElementTree, path: Path) -> None:
    """Write through a temporary file, so an interrupted write never leaves
    half a map where the old one was."""
    temporary = path.with_name(path.name + ".tmp")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    os.replace(temporary, path)
