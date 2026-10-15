"""Build one QGIS project per body of a shamash map project.

Written by `shamash map qgis` next to the project.json it reads; runs inside
QGIS's own Python, never shamash's. From a shell:

    QT_QPA_PLATFORM=offscreen python3 qgis/build_project.py [--overwrite]

or from the QGIS Python console:

    exec(open("/abs/path/qgis/build_project.py").read(), {"__file__": "/abs/path/qgis/build_project.py"})

For each body whose map.png is exported and georeferenced (`shamash map
georef`), it writes qgis/<id>.qgz: the map as a basemap, on the body's
equirectangular CRS. Every projection shamash knows for the body is also
saved as a user-defined CRS in your QGIS profile, by name, so the canvas can
be switched to a polar view from the CRS picker; re-running updates those
entries instead of duplicating them.

Each body also gets <id>/tectonics/plates.gpkg, created once and never
overwritten, holding the three layers `shamash map tectonics` reads -- plates
(polygons with a plate_id and a name), motion (one line per plate, from where
a point of it is at the start of the timeline to where it ends up) and
continents (polygons of continental crust) -- and, once
build_tectonics.py has run, the reconstructed continents and plates at every
time step, the present (0 Ma) one shown.

Plain Python 3.9 and the QGIS API only: QGIS 3 still ships older Pythons.
QGIS 3.30 or later, for Qgis.WkbType.
"""

import json
import sys
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsArrowSymbolLayer,
    QgsBilinearRasterResampler,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransformContext,
    QgsField,
    QgsFields,
    QgsFillSymbol,
    QgsLineSymbol,
    QgsProject,
    QgsRasterLayer,
    QgsVectorFileWriter,
    QgsVectorLayer,
)

try:  # QGIS 3.38+ and 4 take QMetaType; older QGIS 3 only QVariant
    from qgis.PyQt.QtCore import QMetaType

    INT, STRING = QMetaType.Type.Int, QMetaType.Type.QString
except (ImportError, AttributeError):
    from qgis.PyQt.QtCore import QVariant

    INT, STRING = QVariant.Int, QVariant.String

from qgis.PyQt.QtGui import QColor

HERE = Path(__file__).resolve().parent

#: The layers of a body's plates.gpkg: name -> (geometry type, fields).
TECTONIC_LAYERS = (
    ("plates", Qgis.WkbType.MultiPolygon, (("plate_id", INT), ("name", STRING))),
    ("motion", Qgis.WkbType.LineString, (("plate_id", INT),)),
    ("continents", Qgis.WkbType.MultiPolygon, (("name", STRING),)),
)

#: Symbol properties per layer, plus the reconstructed copies' look.
STYLES = {
    "plates": (
        QgsFillSymbol,
        {"color": "0,0,0,0", "outline_color": "200,40,40", "outline_width": "0.8"},
    ),
    "continents": (
        QgsFillSymbol,
        {"color": "150,120,70,90", "outline_color": "90,70,40", "outline_width": "0.4"},
    ),
    "reconstructed continents": (
        QgsFillSymbol,
        {
            "color": "120,140,80,170",
            "outline_color": "50,60,30",
            "outline_width": "0.4",
        },
    ),
    "reconstructed plates": (
        QgsFillSymbol,
        {"color": "0,0,0,0", "outline_color": "40,40,200", "outline_width": "0.6"},
    ),
}


def register_user_crs(crs):
    """Add the CRS to the profile's user CRSs, or update the one of that name."""
    registry = QgsApplication.coordinateReferenceSystemRegistry()
    name = crs.description()
    for existing in registry.userCrsList():
        if existing.name == name:
            registry.updateUserCrs(existing.id, crs, name, Qgis.CrsDefinitionFormat.Wkt)
            return
    registry.addUserCrs(crs, name, Qgis.CrsDefinitionFormat.Wkt)


def basemap(body, crs):
    """The body's map.png as a raster layer, refusing one GDAL cannot place."""
    raster = (HERE / body["raster"]).resolve()
    layer = QgsRasterLayer(str(raster), "{} basemap".format(body["name"]))
    if not layer.isValid():
        raise RuntimeError("{}: QGIS cannot read it".format(raster))
    if layer.crs() != crs:
        raise RuntimeError(
            "{}: not georeferenced on {}'s CRS; run `shamash map georef` on the "
            "project".format(raster, body["name"])
        )
    for zoom in ("ZoomedIn", "ZoomedOut"):
        getattr(layer.resampleFilter(), "set{}Resampler".format(zoom))(
            QgsBilinearRasterResampler()
        )
    return layer


def create_plates_gpkg(path, crs):
    """The empty plates.gpkg, on the body's geographic CRS. An existing one
    is the user's drawing and is never touched."""
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    for index, (name, geometry, columns) in enumerate(TECTONIC_LAYERS):
        fields = QgsFields()
        for column, kind in columns:
            fields.append(QgsField(column, kind))
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        options.layerName = name
        if index:
            options.actionOnExistingFile = (
                QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
            )
        writer = QgsVectorFileWriter.create(
            str(path), fields, geometry, crs, QgsCoordinateTransformContext(), options
        )
        if writer.hasError():
            raise RuntimeError("{}: {}".format(path, writer.errorMessage()))
        del writer  # closes the layer
    print("created", path)


def styled(layer, style):
    symbol_class, properties = STYLES[style]
    layer.renderer().setSymbol(symbol_class.createSimple(properties))
    return layer


def motion_symbol():
    """A red arrow from where a plate's point starts to where it ends."""
    symbol = QgsLineSymbol()
    arrow = QgsArrowSymbolLayer()
    arrow.setIsCurved(False)
    arrow.setArrowWidth(0.8)
    arrow.setArrowStartWidth(0.8)
    arrow.setHeadLength(3.0)
    arrow.setHeadThickness(2.0)
    arrow.subSymbol().setColor(QColor(200, 40, 40))
    symbol.changeSymbolLayer(0, arrow)
    return symbol


def add_tectonics(project, body, tectonics, crs):
    """The drawable plates/motion/continents layers on top, then whatever
    the last reconstruction left, both above the basemap."""
    gpkg = (HERE / tectonics["gpkg"]).resolve()
    root = project.layerTreeRoot()
    reconstructed = (HERE / tectonics["reconstructed"]).resolve()
    if reconstructed.is_dir():
        files = sorted(
            reconstructed.glob("*_*Ma.geojson"),
            key=lambda p: float(p.stem.split("_")[-1][:-2]),
        )
        if files:
            group = root.insertGroup(0, "tectonics: reconstructed")
            for path in files:
                kind, time = path.stem.split("_")
                layer = QgsVectorLayer(str(path), "{} {}".format(kind, time), "ogr")
                if not layer.isValid():
                    raise RuntimeError("{}: QGIS cannot read it".format(path))
                # GeoJSON claims WGS 84; these are the body's own degrees.
                layer.setCrs(crs)
                project.addMapLayer(styled(layer, "reconstructed " + kind), False)
                node = group.addLayer(layer)
                node.setItemVisibilityChecked(time == "0Ma")
            group.setExpanded(False)
    drawn = root.insertGroup(0, "tectonics: drawn")
    for name, _, _ in reversed(TECTONIC_LAYERS):
        layer = QgsVectorLayer(
            "{}|layername={}".format(gpkg, name),
            "{} {}".format(body["name"], name),
            "ogr",
        )
        if not layer.isValid():
            raise RuntimeError("{}: no layer {}".format(gpkg, name))
        if name == "motion":
            layer.renderer().setSymbol(motion_symbol())
        else:
            styled(layer, name)
        project.addMapLayer(layer, False)
        drawn.addLayer(layer)


def build(overwrite):
    bodies = json.loads((HERE / "project.json").read_text(encoding="utf-8"))["bodies"]
    exported = [b for b in bodies if (HERE / b["raster"]).is_file()]
    if not exported:
        raise RuntimeError("no body has an exported map.png yet")
    targets = {b["id"]: HERE / "{}.qgz".format(b["id"]) for b in exported}
    taken = [str(path) for path in targets.values() if path.exists()]
    if taken and not overwrite:
        raise RuntimeError(
            "would overwrite {}; pass --overwrite, or delete them".format(
                ", ".join(taken)
            )
        )

    for body in exported:
        crs = QgsCoordinateReferenceSystem.fromWkt(body["crs"]["equirectangular"])
        layer = basemap(body, crs)
        for wkt in body["crs"].values():
            register_user_crs(QgsCoordinateReferenceSystem.fromWkt(wkt))
        project = QgsProject()
        project.setCrs(crs)
        project.setTitle(body["name"])
        project.addMapLayer(layer)
        tectonics = body.get("tectonics")
        if tectonics:
            geographic = QgsCoordinateReferenceSystem.fromWkt(body["crs"]["geographic"])
            create_plates_gpkg((HERE / tectonics["gpkg"]).resolve(), geographic)
            add_tectonics(project, body, tectonics, geographic)
        if not project.write(str(targets[body["id"]])):
            raise RuntimeError("{}: {}".format(targets[body["id"]], project.error()))
        print("wrote", targets[body["id"]])
    for body in bodies:
        if body not in exported:
            print("skipped {}: no map.png exported yet".format(body["id"]))


app = QgsApplication.instance()
standalone = app is None
if standalone:
    app = QgsApplication([], False)
    app.initQgis()
try:
    build("--overwrite" in sys.argv[1:])
finally:
    if standalone:
        app.exitQgis()
