import json
import sys
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsBilinearRasterResampler,
    QgsCoordinateReferenceSystem,
    QgsProject,
    QgsRasterLayer,
)

HERE = Path(__file__).resolve().parent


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


def build(overwrite):
    bodies = json.loads((HERE / "project.json").read_text(encoding="utf-8"))["bodies"]
    exported = [b for b in bodies if (HERE / b["raster"]).is_file()]
    if not exported:
        raise RuntimeError("no body has an exported map.png yet")
    targets = {b["id"]: HERE / "{}.qgz".format(b["id"]) for b in exported}
    taken = [str(path) for path in targets.values() if path.exists()]
    if taken and not overwrite:
        raise RuntimeError(
            "would overwrite {}; pass --overwrite, or delete them".format(", ".join(taken))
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
