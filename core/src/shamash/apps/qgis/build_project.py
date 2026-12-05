import json
import os
import sys
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsArrowSymbolLayer,
    QgsBilinearRasterResampler,
    QgsCategorizedSymbolRenderer,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransformContext,
    QgsField,
    QgsFields,
    QgsColorRampShader,
    QgsFeature,
    QgsFillSymbol,
    QgsHillshadeRenderer,
    QgsLineSymbol,
    QgsMapLayer,
    QgsMarkerLineSymbolLayer,
    QgsMarkerSymbol,
    QgsMultiBandColorRenderer,
    QgsPalLayerSettings,
    QgsPalettedRasterRenderer,
    QgsProject,
    QgsProperty,
    QgsRasterLayer,
    QgsRasterShader,
    QgsRendererCategory,
    QgsSingleBandPseudoColorRenderer,
    QgsSymbolLayer,
    QgsUserProfileManager,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QCoreApplication, QStandardPaths

try:
    from qgis.PyQt.QtCore import QMetaType

    INT, STRING = QMetaType.Type.Int, QMetaType.Type.QString
    DOUBLE = QMetaType.Type.Double
except (ImportError, AttributeError):
    from qgis.PyQt.QtCore import QVariant

    INT, STRING = QVariant.Int, QVariant.String
    DOUBLE = QVariant.Double

from qgis.PyQt.QtGui import QColor

HERE = Path(__file__).resolve().parent
REFRESH_MS = 5000

MOTION_COLUMNS = (("direction", DOUBLE), ("speed", DOUBLE), ("spin", DOUBLE))

TECTONIC_LAYERS = (
    (
        "plates",
        Qgis.WkbType.MultiPolygon,
        (("plate_id", INT), ("name", STRING)) + MOTION_COLUMNS,
    ),
    ("continents", Qgis.WkbType.MultiPolygon, (("name", STRING),)),
)

OLD_MOTION_LAYER = ("motion", Qgis.WkbType.LineString, (("plate_id", INT),))

MOTION_LABEL = (
    'if(coalesce("speed", 0) > 0 or coalesce("spin", 0) <> 0, '
    "format_number(coalesce(\"speed\", 0), 0) || ' mm/yr ' || "
    "lpad(format_number(coalesce(\"direction\", 0), 0), 3, '0') || '\u00b0' || "
    "if(coalesce(\"spin\", 0) <> 0, ' \u21ba' || format_number(\"spin\", 2), ''), '')"
)

AREA_LAYERS = (("areas", Qgis.WkbType.MultiPolygon, (("name", STRING),)),)

CONTINENT_LAYERS = (("continents", Qgis.WkbType.MultiPolygon, (("name", STRING),)),)

CITY_LAYERS = (
    ("cities", Qgis.WkbType.Point, (("name", STRING), ("population", DOUBLE))),
)

STYLES = {
    "areas": (
        QgsFillSymbol,
        {
            "color": "230,120,30,40",
            "outline_color": "230,120,30",
            "outline_width": "0.6",
            "outline_style": "dash",
        },
    ),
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
    registry = QgsApplication.coordinateReferenceSystemRegistry()
    name = crs.description()
    for existing in registry.userCrsList():
        if existing.name == name:
            registry.updateUserCrs(existing.id, crs, name, Qgis.CrsDefinitionFormat.Wkt)
            return
    registry.addUserCrs(crs, name, Qgis.CrsDefinitionFormat.Wkt)


def basemap(body, crs):
    raster = (HERE / body["raster"]).resolve()
    layer = QgsRasterLayer(str(raster), "{} basemap".format(body["name"]))
    if not layer.isValid():
        raise RuntimeError("{}: QGIS cannot read it".format(raster))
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
    if path.exists():
        add_motion_columns(path)
        return
    old_seed = (seed / "motion.geojson").is_file()
    create_gpkg(path, TECTONIC_LAYERS + ((OLD_MOTION_LAYER,) if old_seed else ()), crs)
    if seed.is_dir():
        fill_from_seed(path, seed)


def add_motion_columns(path):
    plates = QgsVectorLayer("{}|layername=plates".format(path), "plates", "ogr")
    if not plates.isValid():
        raise RuntimeError("{}: no layer plates".format(path))
    names = plates.fields().names()
    missing = [QgsField(c, kind) for c, kind in MOTION_COLUMNS if c not in names]
    if not missing:
        return
    if not plates.dataProvider().addAttributes(missing):
        raise RuntimeError("{}: could not add {}".format(path, missing))
    print("added", ", ".join(f.name() for f in missing), "to", path)


def create_gpkg(path, layers, crs):
    path.parent.mkdir(parents=True, exist_ok=True)
    for index, (name, geometry, columns) in enumerate(layers):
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
        del writer
    print("created", path)


def fill_from_seed(path, seed):
    for name, columns in (
        (
            "plates",
            {
                "plate_id": "PLATEID1",
                "name": "NAME",
                **{column: column for column, _ in MOTION_COLUMNS},
            },
        ),
        ("motion", {"plate_id": "PLATEID1"}),
        ("continents", {"name": "NAME"}),
    ):
        if name == "motion" and not (seed / "motion.geojson").is_file():
            continue
        source = QgsVectorLayer(str(seed / (name + ".geojson")), name, "ogr")
        target = QgsVectorLayer("{}|layername={}".format(path, name), name, "ogr")
        if not (source.isValid() and target.isValid()):
            raise RuntimeError("{}: cannot copy {} from {}".format(path, name, seed))
        features = []
        for item in source.getFeatures():
            feature = QgsFeature(target.fields())
            feature.setGeometry(item.geometry())
            for column, key in columns.items():
                if key in source.fields().names():
                    feature[column] = item[key]
            features.append(feature)
        if not target.dataProvider().addFeatures(features):
            raise RuntimeError("{}: could not write {}".format(path, name))


def styled(layer, style):
    symbol_class, properties = STYLES[style]
    layer.renderer().setSymbol(symbol_class.createSimple(properties))
    return layer


def motion_symbol():
    symbol = QgsLineSymbol.createSimple({"color": "200,40,40", "width": "0.8"})
    head = QgsMarkerLineSymbolLayer()
    head.setPlacements(Qgis.MarkerLinePlacement.LastVertex)
    head.setSubSymbol(
        QgsMarkerSymbol.createSimple(
            {"name": "filled_arrowhead", "color": "200,40,40", "size": "4"}
        )
    )
    symbol.appendSymbolLayer(head)
    return symbol


def add_terrain(project, body):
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


def add_convection(project, body, crs):
    folder = (HERE / body["convection"]).resolve()
    if not (folder / "convection.asc").is_file():
        return
    group = project.layerTreeRoot().insertGroup(0, "convection")
    flow = QgsVectorLayer(str(folder / "flow.geojson"), "mantle flow", "ogr")
    flow.setCrs(crs)
    flow.renderer().setSymbol(wind_symbol(QColor(120, 40, 20)))
    potential = pseudocolour(
        climate_raster(
            folder / "convection.asc", "convection: rising (red) to sinking (blue)", crs
        ),
        ((-2.5, "#2b4c9b"), (0, "#f2f0e8"), (2.5, "#b2302a")),
    )
    for layer in (flow, potential):
        project.addMapLayer(layer, False)
        group.addLayer(layer)
    group.setItemVisibilityChecked(False)
    group.setExpanded(False)


def add_climate(project, body, crs):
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


def add_erosion(project, body, crs):
    if not (HERE / body["climate"]).resolve().joinpath("planet.json").is_file():
        return
    folder = (HERE / body["erosion"]).resolve()
    group = project.layerTreeRoot().insertGroup(0, "erosion")
    change = folder / "change.png"
    if not change.is_file() or not (folder / "erosion.json").is_file():
        return
    reach = json.loads((folder / "erosion.json").read_text(encoding="utf-8"))[
        "change_range"
    ][1]
    layer = QgsRasterLayer(
        str(change), "{} erosion and deposition, m".format(body["name"])
    )
    if not layer.isValid():
        raise RuntimeError("{}: QGIS cannot read it".format(change))
    pseudocolour(
        layer,
        (
            (-reach, "#b2182b"),
            (-reach / 10, "#ef8a62"),
            (0, "#f7f7f7"),
            (reach / 10, "#67a9cf"),
            (reach, "#2166ac"),
        ),
    )
    project.addMapLayer(layer, False)
    group.addLayer(layer).setItemVisibilityChecked(False)


ROAD_SYMBOLS = (
    ("highway", "138,42,26", "1.0", "solid"),
    ("road", "160,82,45", "0.6", "solid"),
    ("track", "138,106,74", "0.3", "solid"),
    ("lane", "42,90,154", "0.4", "dash"),
)

DUNE_COLOURS = (
    ("transverse", "224,184,96,110"),
    ("linear", "214,150,70,110"),
    ("star", "190,110,60,110"),
)


def add_areas(project, body, crs):
    path = (HERE / body["areas"]).resolve()
    if not path.exists():
        create_gpkg(path, AREA_LAYERS, crs)
    drawn = QgsVectorLayer(
        "{}|layername=areas".format(path),
        "{} areas (labelled by fid)".format(body["name"]),
        "ogr",
    )
    if not drawn.isValid():
        raise RuntimeError("{}: no layer areas".format(path))
    styled(drawn, "areas")
    labels = QgsPalLayerSettings()
    labels.fieldName = "$id || coalesce(' ' || \"name\", '')"
    labels.isExpression = True
    drawn.setLabeling(QgsVectorLayerSimpleLabeling(labels))
    drawn.setLabelsEnabled(True)
    project.addMapLayer(drawn, False)
    project.layerTreeRoot().insertLayer(0, drawn)


def add_continents(project, body, crs):
    path = (HERE / body["continents"]).resolve()
    if not path.exists():
        create_gpkg(path, CONTINENT_LAYERS, crs)
    drawn = QgsVectorLayer(
        "{}|layername=continents".format(path),
        "{} continents for the terrain (terrain.continents 1)".format(body["name"]),
        "ogr",
    )
    if not drawn.isValid():
        raise RuntimeError("{}: no layer continents".format(path))
    styled(drawn, "continents")
    project.addMapLayer(drawn, False)
    project.layerTreeRoot().insertLayer(0, drawn)


def add_deserts(project, body, crs):
    folder = (HERE / body["deserts"]).resolve()
    if not (folder / "ergs.geojson").is_file():
        return
    group = project.layerTreeRoot().insertGroup(0, "deserts")
    ergs = QgsVectorLayer(str(folder / "ergs.geojson"), "sand seas by dune type", "ogr")
    ergs.setCrs(crs)
    ergs.setRenderer(
        QgsCategorizedSymbolRenderer(
            "dune_type",
            [
                QgsRendererCategory(
                    kind,
                    QgsFillSymbol.createSimple(
                        {
                            "color": colour,
                            "outline_color": "140,100,40",
                            "outline_width": "0.3",
                        }
                    ),
                    kind,
                )
                for kind, colour in DUNE_COLOURS
            ],
        )
    )
    crests = QgsVectorLayer(str(folder / "crests.geojson"), "dune crests", "ogr")
    crests.setCrs(crs)
    crests.renderer().setSymbol(
        QgsLineSymbol.createSimple({"color": "120,80,30", "width": "0.2"})
    )
    for layer in (crests, ergs):
        if not layer.isValid():
            raise RuntimeError("{}: QGIS cannot read it".format(layer.source()))
        project.addMapLayer(layer, False)
        group.addLayer(layer)


LAKE_COLOURS = (
    ("lake", "46,92,160"),
    ("terminal lake", "86,140,190"),
    ("salt flat", "236,226,200"),
)
STROKE_WIDTH = getattr(QgsSymbolLayer, "PropertyStrokeWidth", None)
MARKER_SIZE = getattr(QgsSymbolLayer, "PropertySize", None)


def add_hydrology(project, body, crs):
    folder = (HERE / body["hydrology"]).resolve()
    if not (folder / "rivers.geojson").is_file():
        return
    group = project.layerTreeRoot().insertGroup(0, "hydrology")
    lakes = QgsVectorLayer(str(folder / "lakes.geojson"), "lakes", "ogr")
    lakes.setCrs(crs)
    lakes.setRenderer(
        QgsCategorizedSymbolRenderer(
            "kind",
            [
                QgsRendererCategory(
                    kind,
                    QgsFillSymbol.createSimple(
                        {"color": colour, "outline_style": "no"}
                    ),
                    kind,
                )
                for kind, colour in LAKE_COLOURS
            ],
        )
    )
    rivers = QgsVectorLayer(str(folder / "rivers.geojson"), "rivers", "ogr")
    rivers.setCrs(crs)
    symbol = QgsLineSymbol.createSimple({"color": "46,92,160", "capstyle": "round"})
    width = (
        STROKE_WIDTH
        if STROKE_WIDTH is not None
        else QgsSymbolLayer.Property.StrokeWidth
    )
    symbol.symbolLayer(0).setDataDefinedProperty(
        width, QgsProperty.fromExpression('0.12 * "order"')
    )
    rivers.renderer().setSymbol(symbol)
    for layer in (rivers, lakes):
        project.addMapLayer(layer, False)
        group.addLayer(layer)


def add_networks(project, body, crs):
    if not (HERE / body["climate"]).resolve().joinpath("planet.json").is_file():
        return
    folder = (HERE / body["networks"]).resolve()
    fixed = (HERE / body["fixed_cities"]).resolve()
    if not fixed.exists():
        create_gpkg(fixed, CITY_LAYERS, crs)
    group = project.layerTreeRoot().insertGroup(0, "networks")
    drawn = QgsVectorLayer(
        "{}|layername=cities".format(fixed),
        "{} fixed cities (name, population)".format(body["name"]),
        "ogr",
    )
    if not drawn.isValid():
        raise RuntimeError("{}: no layer cities".format(fixed))
    drawn.renderer().setSymbol(
        QgsMarkerSymbol.createSimple(
            {"name": "star", "color": "230,120,30", "size": "4"}
        )
    )
    project.addMapLayer(drawn, False)
    group.addLayer(drawn)
    if not (folder / "cities.geojson").is_file():
        return
    cities = QgsVectorLayer(str(folder / "cities.geojson"), "cities", "ogr")
    cities.setCrs(crs)
    symbol = QgsMarkerSymbol.createSimple(
        {"name": "circle", "color": "240,224,192", "outline_color": "64,32,16"}
    )
    size = MARKER_SIZE if MARKER_SIZE is not None else QgsSymbolLayer.Property.Size
    symbol.symbolLayer(0).setDataDefinedProperty(
        size, QgsProperty.fromExpression('1 + 6 * sqrt("population" / 1000000)')
    )
    cities.renderer().setSymbol(symbol)
    labels = QgsPalLayerSettings()
    labels.fieldName = 'coalesce("name", \'city \' || "rank")'
    labels.isExpression = True
    cities.setLabeling(QgsVectorLayerSimpleLabeling(labels))
    cities.setLabelsEnabled(True)
    suitability = QgsRasterLayer(
        str(folder / "suitability.png"), "where cities would thrive"
    )
    layers = [cities]
    if (folder / "roads.geojson").is_file():
        roads = QgsVectorLayer(
            str(folder / "roads.geojson"), "roads and sea lanes", "ogr"
        )
        roads.setCrs(crs)
        roads.setRenderer(
            QgsCategorizedSymbolRenderer(
                "class",
                [
                    QgsRendererCategory(
                        name,
                        QgsLineSymbol.createSimple(
                            {"color": colour, "width": width, "line_style": style}
                        ),
                        name,
                    )
                    for name, colour, width, style in ROAD_SYMBOLS
                ],
            )
        )
        layers.append(roads)
    placed = folder / "objects.geojson"
    if placed.is_file() and json.loads(placed.read_text(encoding="utf-8"))["features"]:
        objects = QgsVectorLayer(str(placed), "objects", "ogr")
        objects.setCrs(crs)
        objects.renderer().setSymbol(
            QgsMarkerSymbol.createSimple(
                {"name": "triangle", "color": "64,32,16", "size": "2.5"}
            )
        )
        kinds = QgsPalLayerSettings()
        kinds.fieldName = "kind"
        objects.setLabeling(QgsVectorLayerSimpleLabeling(kinds))
        objects.setLabelsEnabled(True)
        layers.append(objects)
    for layer in layers + [suitability]:
        if not layer.isValid():
            raise RuntimeError("{}: QGIS cannot read it".format(layer.source()))
        project.addMapLayer(layer, False)
        group.addLayer(layer).setItemVisibilityChecked(layer is not suitability)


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


def refreshed(project):
    if not hasattr(QgsMapLayer, "setAutoRefreshMode"):
        print(
            "QGIS {} has no reload-data auto-refresh (3.34+): reopen the project to see rebuilt layers".format(
                Qgis.QGIS_VERSION
            )
        )
        return
    for layer in project.mapLayers().values():
        if ".gpkg" not in layer.source():
            layer.setAutoRefreshMode(Qgis.AutoRefreshMode.ReloadData)
            layer.setAutoRefreshInterval(REFRESH_MS)


def add_tectonics(project, body, folder, crs, latest):
    gpkg = (HERE / folder["gpkg"]).resolve()
    tectonics_group = project.layerTreeRoot().insertGroup(
        0, "tectonics {}".format(folder["name"])
    )
    tectonics_group.setItemVisibilityChecked(latest)
    tectonics_group.setExpanded(latest)
    reconstructed = (HERE / folder["reconstructed"]).resolve()
    if reconstructed.is_dir():
        files = sorted(
            reconstructed.glob("*_*Ma.geojson"),
            key=lambda p: float(p.stem.split("_")[-1][:-2]),
        )
        if files:
            group = tectonics_group.addGroup("reconstructed")
            for path in files:
                kind, time = path.stem.split("_")
                layer = QgsVectorLayer(str(path), "{} {}".format(kind, time), "ogr")
                if not layer.isValid():
                    raise RuntimeError("{}: QGIS cannot read it".format(path))
                layer.setCrs(crs)
                project.addMapLayer(styled(layer, "reconstructed " + kind), False)
                node = group.addLayer(layer)
                node.setItemVisibilityChecked(time == "0Ma")
            group.setExpanded(False)
    drawn = tectonics_group.insertGroup(0, "drawn")
    old_motion = QgsVectorLayer(
        "{}|layername=motion".format(gpkg),
        "{} motion (old arrows, no longer read)".format(body["name"]),
        "ogr",
    )
    if old_motion.isValid():
        old_motion.renderer().setSymbol(motion_symbol())
        old_motion.setReadOnly(True)
        project.addMapLayer(old_motion, False)
        drawn.addLayer(old_motion).setItemVisibilityChecked(False)
    for name, _, _ in reversed(TECTONIC_LAYERS):
        layer = QgsVectorLayer(
            "{}|layername={}".format(gpkg, name),
            "{} {}".format(body["name"], name),
            "ogr",
        )
        if not layer.isValid():
            raise RuntimeError("{}: no layer {}".format(gpkg, name))
        styled(layer, name)
        if name == "plates":
            labels = QgsPalLayerSettings()
            labels.fieldName = MOTION_LABEL
            labels.isExpression = True
            text = labels.format()
            text.setSize(7)
            halo = text.buffer()
            halo.setEnabled(True)
            halo.setSize(0.7)
            halo.setColor(QColor("white"))
            text.setBuffer(halo)
            labels.setFormat(text)
            layer.setLabeling(QgsVectorLayerSimpleLabeling(labels))
            layer.setLabelsEnabled(True)
        layer.setReadOnly(not latest)
        project.addMapLayer(layer, False)
        drawn.addLayer(layer)
    seed = (HERE / folder["seed"]).resolve()
    if (seed / "plates.json").is_file():
        generated = tectonics_group.insertGroup(1, "generated")
        for name, _, _ in reversed(TECTONIC_LAYERS):
            layer = QgsVectorLayer(
                str(seed / (name + ".geojson")), "generated {}".format(name), "ogr"
            )
            if not layer.isValid():
                raise RuntimeError("{}: QGIS cannot read {}.geojson".format(seed, name))
            layer.setCrs(crs)
            layer.setReadOnly(True)
            project.addMapLayer(styled(layer, name), False)
            generated.addLayer(layer)
        generated.setItemVisibilityChecked(False)
        generated.setExpanded(False)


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
        folders = body.get("tectonics", [])
        geographic = QgsCoordinateReferenceSystem.fromWkt(body["crs"]["geographic"])
        if "climate" in body:
            add_climate(project, body, geographic)
        if "erosion" in body:
            add_erosion(project, body, geographic)
        if "hydrology" in body:
            add_hydrology(project, body, geographic)
        if "deserts" in body:
            add_deserts(project, body, geographic)
        if "networks" in body:
            add_networks(project, body, geographic)
        if "convection" in body:
            add_convection(project, body, geographic)
        for index, folder in enumerate(folders):
            create_plates_gpkg(
                (HERE / folder["gpkg"]).resolve(),
                (HERE / folder["seed"]).resolve(),
                geographic,
            )
            add_tectonics(project, body, folder, geographic, index == len(folders) - 1)
        if "continents" in body:
            add_continents(project, body, geographic)
        if "areas" in body:
            add_areas(project, body, geographic)
        refreshed(project)
        if not project.write(str(targets[body["id"]])):
            raise RuntimeError("{}: {}".format(targets[body["id"]], project.error()))
        print("wrote", targets[body["id"]])
    for body in bodies:
        if body not in exported:
            print("skipped {}: no map.png exported yet".format(body["id"]))


def profile_folder():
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
