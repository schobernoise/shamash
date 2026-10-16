"""Build one QGIS project per body of a shamash map project.

Written by `shamash map qgis` next to the project.json it reads; runs inside
QGIS's own Python, never shamash's. From a shell:

    QT_QPA_PLATFORM=offscreen python3 qgis/build_project.py [--overwrite]

or from the QGIS Python console:

    exec(open("/abs/path/qgis/build_project.py").read(), {"__file__": "/abs/path/qgis/build_project.py"})

For each body whose map.png is exported and georeferenced (`shamash map
georeference`), it writes qgis/<id>.qgz: the map as a basemap, on the body's
equirectangular CRS. Every projection shamash knows for the body is also
saved as a user-defined CRS in your QGIS profile, by name, so the canvas can
be switched to a polar view from the CRS picker; re-running updates those
entries instead of duplicating them.

Each tectonics phase of a body (<id>/tectonics/phase-N) gets its
plates.gpkg, created once and never overwritten, holding the three layers
`shamash map tectonics` reads -- plates (polygons with a plate_id and a
name), motion (one line per plate, from where a point of it is at the start
of the timeline to where it ends up) and continents (polygons of continental
crust). A phase started by `shamash map next-phase` has its plates and
continents filled from its seed/, the previous phase's present. Each phase is
a group, with the reconstructed continents and plates at every time step
once build_tectonics.py has run; only the latest phase is editable. Below
them, once `shamash map terrain` has run, a terrain group holds the DEM,
and once `shamash map climate` has, a climate group: Köppen-Geiger classes
in their usual colours, mean temperature, precipitation, the surface winds
at both solstices and the wind-driven ocean currents.

The basemap is drawn from bands 1-3 alone, so an export that gains or loses
its alpha band keeps drawing; unpainted pixels show white rather than clear.

Plain Python 3.9 and the QGIS API only: QGIS 3 still ships older Pythons.
QGIS 3.30 or later, for Qgis.WkbType.
"""

import json
import os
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
    QgsColorRampShader,
    QgsFeature,
    QgsFillSymbol,
    QgsHillshadeRenderer,
    QgsLineSymbol,
    QgsMultiBandColorRenderer,
    QgsPalettedRasterRenderer,
    QgsProject,
    QgsRasterLayer,
    QgsRasterShader,
    QgsSingleBandPseudoColorRenderer,
    QgsUserProfileManager,
    QgsVectorFileWriter,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QCoreApplication, QStandardPaths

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
    # GDAL rewrites map.png.aux.xml as WKT1 when QGIS computes statistics,
    # and the WKT1 CRS never compares equal: compare what places the raster.
    if layer.crs().toProj() != crs.toProj():
        raise RuntimeError(
            "{}: not georeferenced on {}'s CRS; run `shamash map georeference` on the "
            "project".format(raster, body["name"])
        )
    layer.setRenderer(QgsMultiBandColorRenderer(layer.dataProvider(), 1, 2, 3))
    for zoom in ("ZoomedIn", "ZoomedOut"):
        getattr(layer.resampleFilter(), "set{}Resampler".format(zoom))(
            QgsBilinearRasterResampler()
        )
    return layer


def create_plates_gpkg(path, seed, crs):
    """The phase's plates.gpkg on the body's geographic CRS, empty or filled
    from its seed. An existing one is the user's drawing and is never touched."""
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
    if seed.is_dir():
        fill_from_seed(path, seed)
    print("created", path)


def fill_from_seed(path, seed):
    """Copy the seed's plates (PLATEID1, NAME) and continents (NAME) into the
    new plates.gpkg; the motion layer stays empty for the next arrows."""
    for name, columns in (
        ("plates", {"plate_id": "PLATEID1", "name": "NAME"}),
        ("continents", {"name": "NAME"}),
    ):
        source = QgsVectorLayer(str(seed / (name + ".geojson")), name, "ogr")
        target = QgsVectorLayer("{}|layername={}".format(path, name), name, "ogr")
        if not (source.isValid() and target.isValid()):
            raise RuntimeError("{}: cannot copy {} from {}".format(path, name, seed))
        features = []
        for item in source.getFeatures():
            feature = QgsFeature(target.fields())
            feature.setGeometry(item.geometry())
            for column, key in columns.items():
                feature[column] = item[key]
            features.append(feature)
        if not target.dataProvider().addFeatures(features):
            raise RuntimeError("{}: could not write {}".format(path, name))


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


def add_terrain(project, body):
    """The body's DEM (`shamash map terrain`), when there is one: coloured by
    height over the map's elevation range, under a hillshade at true scale."""
    path = (HERE / body["terrain"]).resolve()
    if not path.is_file():
        return
    low, high = body["elevation"]
    stops = (
        (low, "#0b1d4a"),
        (low / 2, "#1f4f8f"),
        (-200.0, "#8fc0e8"),
        (0.0, "#4f8f3f"),
        (high / 6, "#c8c07a"),
        (high / 2, "#8a6a4a"),
        (high, "#ffffff"),
    )
    colour = QgsRasterLayer(str(path), "{} terrain".format(body["name"]))
    shade = QgsRasterLayer(str(path), "{} hillshade".format(body["name"]))
    if not (colour.isValid() and shade.isValid()):
        raise RuntimeError("{}: QGIS cannot read it".format(path))
    ramp = QgsColorRampShader(low, high)
    ramp.setColorRampType(QgsColorRampShader.Type.Interpolated)
    ramp.setColorRampItemList(
        [QgsColorRampShader.ColorRampItem(v, QColor(c)) for v, c in stops]
    )
    shader = QgsRasterShader(low, high)
    shader.setRasterShaderFunction(ramp)
    renderer = QgsSingleBandPseudoColorRenderer(colour.dataProvider(), 1, shader)
    renderer.setClassificationMin(low)
    renderer.setClassificationMax(high)
    colour.setRenderer(renderer)
    hillshade = QgsHillshadeRenderer(shade.dataProvider(), 1, 315, 40)
    hillshade.setOpacity(0.5)
    shade.setRenderer(hillshade)
    group = project.layerTreeRoot().insertGroup(0, "terrain")
    for layer in (shade, colour):
        project.addMapLayer(layer, False)
        group.addLayer(layer)


def add_climate(project, body, crs):
    """The body's climate (`shamash map climate`), when there is one, as a
    group above the terrain; only the Köppen-Geiger classes start visible."""
    folder = (HERE / body["climate"]).resolve()
    if not (folder / "koppen.asc").is_file():
        return
    group = project.layerTreeRoot().insertGroup(0, "climate")
    layers = []
    for name, title, colour in (
        ("currents.geojson", "ocean currents", QColor(20, 90, 200)),
        ("winds_northern_summer.geojson", "winds, northern summer solstice", None),
        ("winds_northern_winter.geojson", "winds, northern winter solstice", None),
    ):
        if not (folder / name).is_file():
            continue
        layer = QgsVectorLayer(str(folder / name), title, "ogr")
        layer.setCrs(crs)
        layer.renderer().setSymbol(wind_symbol(colour or QColor(30, 30, 30)))
        layers.append(layer)
    classes = json.loads((folder / "koppen.json").read_text(encoding="utf-8"))
    koppen = climate_raster(folder / "koppen.asc", "Köppen-Geiger", crs)
    koppen.setRenderer(
        QgsPalettedRasterRenderer(
            koppen.dataProvider(),
            1,
            [
                QgsPalettedRasterRenderer.Class(c["code"], QColor(*c["rgb"]), c["name"])
                for c in classes
            ],
        )
    )
    layers.append(koppen)
    layers.append(
        pseudocolour(
            climate_raster(
                folder / "temperature_mean_c.asc", "mean temperature, °C", crs
            ),
            (
                (-40, "#2c1a6b"),
                (-10, "#4f8fd0"),
                (0, "#e8f4ff"),
                (15, "#f7d26a"),
                (30, "#c0272d"),
            ),
        )
    )
    layers.append(
        pseudocolour(
            climate_raster(
                folder / "precipitation_mm.asc", "precipitation, mm a year", crs
            ),
            (
                (0, "#f5e6c4"),
                (250, "#d9b26f"),
                (750, "#8cc56a"),
                (1500, "#2f9b5a"),
                (3000, "#1d4f91"),
            ),
        )
    )
    for layer in layers:
        project.addMapLayer(layer, False)
        node = group.addLayer(layer)
        node.setItemVisibilityChecked(layer is koppen)


def climate_raster(path, title, crs):
    layer = QgsRasterLayer(str(path), title)
    if not layer.isValid():
        raise RuntimeError("{}: QGIS cannot read it".format(path))
    layer.setCrs(crs)
    return layer


def pseudocolour(layer, stops):
    ramp = QgsColorRampShader(stops[0][0], stops[-1][0])
    ramp.setColorRampType(QgsColorRampShader.Type.Interpolated)
    ramp.setColorRampItemList(
        [QgsColorRampShader.ColorRampItem(v, QColor(c)) for v, c in stops]
    )
    shader = QgsRasterShader(stops[0][0], stops[-1][0])
    shader.setRasterShaderFunction(ramp)
    renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
    renderer.setClassificationMin(stops[0][0])
    renderer.setClassificationMax(stops[-1][0])
    layer.setRenderer(renderer)
    return layer


def wind_symbol(colour):
    """A thin arrow along each wind or current line."""
    symbol = QgsLineSymbol()
    arrow = QgsArrowSymbolLayer()
    arrow.setIsCurved(False)
    arrow.setArrowWidth(0.25)
    arrow.setArrowStartWidth(0.25)
    arrow.setHeadLength(1.2)
    arrow.setHeadThickness(0.8)
    arrow.subSymbol().setColor(colour)
    symbol.changeSymbolLayer(0, arrow)
    return symbol


def add_phase(project, body, phase, crs, latest):
    """One phase as a group above the basemap: its drawable plates/motion/
    continents layers, then whatever its reconstruction left. Earlier phases
    are history: read-only, hidden and collapsed."""
    gpkg = (HERE / phase["gpkg"]).resolve()
    phase_group = project.layerTreeRoot().insertGroup(
        0, "tectonics {}".format(phase["name"])
    )
    phase_group.setItemVisibilityChecked(latest)
    phase_group.setExpanded(latest)
    reconstructed = (HERE / phase["reconstructed"]).resolve()
    if reconstructed.is_dir():
        files = sorted(
            reconstructed.glob("*_*Ma.geojson"),
            key=lambda p: float(p.stem.split("_")[-1][:-2]),
        )
        if files:
            group = phase_group.addGroup("reconstructed")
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
    drawn = phase_group.insertGroup(0, "drawn")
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
        layer.setReadOnly(not latest)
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
        add_terrain(project, body)
        phases = body.get("tectonics", [])
        geographic = QgsCoordinateReferenceSystem.fromWkt(body["crs"]["geographic"])
        if "climate" in body:
            add_climate(project, body, geographic)
        for index, phase in enumerate(phases):
            create_plates_gpkg(
                (HERE / phase["gpkg"]).resolve(),
                (HERE / phase["seed"]).resolve(),
                geographic,
            )
            add_phase(project, body, phase, geographic, index == len(phases) - 1)
        if not project.write(str(targets[body["id"]])):
            raise RuntimeError("{}: {}".format(targets[body["id"]], project.error()))
        print("wrote", targets[body["id"]])
    for body in bodies:
        if body not in exported:
            print("skipped {}: no map.png exported yet".format(body["id"]))


def profile_folder():
    """The profile a QGIS window opens: under QGIS_CUSTOM_CONFIG_PATH, else
    QGIS's own data folder. A standalone QgsApplication left to itself uses
    ~/.local/share/profiles/default, which no QGIS window reads, so the CRSs
    registered there never showed up."""
    QCoreApplication.setOrganizationName("QGIS")
    QCoreApplication.setApplicationName("QGIS{}".format(Qgis.QGIS_VERSION_INT // 10000))
    base = os.environ.get("QGIS_CUSTOM_CONFIG_PATH") or QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppDataLocation
    )
    manager = QgsUserProfileManager(QgsUserProfileManager.resolveProfilesFolder(base))
    return manager.profileForName(manager.defaultProfileName()).folder()


app = QgsApplication.instance()
standalone = app is None
if standalone:
    app = QgsApplication([], False, profile_folder())
    app.initQgis()
    print("QGIS profile:", QgsApplication.qgisSettingsDirPath())
try:
    build("--overwrite" in sys.argv[1:])
finally:
    if standalone:
        app.exitQgis()
