import importlib.metadata
import json
import sys
from pathlib import Path

import shapely
from shapely.geometry import MultiPolygon, mapping, shape
from shapely.ops import unary_union

from orogen import crust, phase, ridges, rotation, tiling

DRAWN_AT_END = 1
BUILT_BY = "orogen.json"


def build(directory: Path, overwrite: bool = False, progress=None) -> None:
    inputs = directory / "gplates"
    settings = phase.settings(directory)
    duration, step = settings["duration"], settings["step"]
    polar_limit = settings["polar_limit"]
    out = (inputs / settings["reconstructed"]).resolve()
    if out.is_dir() and any(out.iterdir()) and not overwrite:
        raise RuntimeError(
            "would overwrite {}; pass --overwrite, or delete it".format(out)
        )
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*_*Ma.geojson"):
        old.unlink()

    drawn, plates, continents, poles, drawn_at, slivers = drawn_phase(
        directory, settings
    )
    sliver_overlap, sliver_gap = slivers

    for t in times(duration, step):
        write_frame(directory, plates, continents, poles, duration, t, drawn_at)
    print("wrote", out)

    print(
        "slivers along shared edges resolved: {:.2%} of the surface where plates "
        "overlapped, {:.2%} where none reached".format(sliver_overlap, sliver_gap)
    )
    start_plates = snapshot(plates, poles, duration, duration, drawn_at)
    tiling.report(stage(duration, drawn_at), start_plates)
    problems = tiling.drawing_problems(drawn, polar_limit)
    for line in problems[: tiling.LISTED]:
        print("  " + line)
    if len(problems) > tiling.LISTED:
        print("  ... and {} smaller ones".format(len(problems) - tiling.LISTED))
    present_plates = snapshot(plates, poles, duration, 0.0, drawn_at)
    present_continents = snapshot(continents, poles, duration, 0.0, drawn_at)
    tiling.report(stage(0.0, drawn_at), present_plates)
    following = (inputs / settings["next"]).resolve()
    following.mkdir(parents=True, exist_ok=True)
    present_crust = crust_at(
        directory, drawn, plates, continents, poles, drawn_at, 0.0, progress
    )
    crust.write(directory, present_crust, following)
    print(
        "crust moved in {:g} Myr steps; continental crust lost beyond {:g} km: "
        "{:.2%}".format(crust.STEP, crust.THICKEST, present_crust["lost"])
    )
    grown, merged, seafloor = ridges.next_state(
        present_plates, present_continents, polar_limit
    )
    print(
        "new seafloor shared out along mid-ocean ridges for the next phase: "
        "{:.2%} of the surface".format(seafloor)
    )
    (out / BUILT_BY).write_text(
        json.dumps({"orogen": version()}) + "\n", encoding="utf-8"
    )
    write_geojson(following / "plates.geojson", grown.items())
    write_geojson(following / "continents.geojson", merged)
    print("wrote", following)
    print(
        "open in GPlates (File > Save Project keeps it as a .gproj):\n"
        '  gplates -f "{}" -f "{}" -f "{}"'.format(
            (inputs / "rotations.rot").resolve(),
            phase.snapshot(directory, "plates", 0.0).resolve(),
            phase.snapshot(directory, "continents", 0.0).resolve(),
        )
    )


def frame(directory: Path, t: float) -> None:
    settings = phase.settings(directory)
    duration = float(settings["duration"])
    if not 0.0 <= t <= duration:
        raise ValueError(
            "{}: a frame lies between 0 and {:g} Ma, not at {:g} Ma".format(
                directory, duration, t
            )
        )
    _, plates, continents, poles, drawn_at, _ = drawn_phase(directory, settings)
    write_frame(directory, plates, continents, poles, duration, t, drawn_at)


def write_frame(directory, plates, continents, poles, duration, t, drawn_at) -> None:
    for kind, features in (("plates", plates), ("continents", continents)):
        write_geojson(
            phase.snapshot(directory, kind, t),
            snapshot(features, poles, duration, t, drawn_at).items(),
        )


def version() -> str:
    return importlib.metadata.version("shamash-orogen")


def built_by(directory: Path) -> str | None:
    record = directory / "reconstructed" / BUILT_BY
    if not record.is_file():
        return None
    return json.loads(record.read_text(encoding="utf-8"))["orogen"]


def snapshot(features, poles, duration, t, drawn_at) -> dict:
    found = {}
    for (plate_id, name), drawn_pieces in features:
        lat, lon, angle = poles.get(plate_id, (90.0, 0.0, 0.0))
        turn = rotation.matrix(lat, lon, angle * (drawn_at - t) / duration)
        found.setdefault((plate_id, name), []).extend(
            rotation.rotated(
                drawn_pieces, turn, "plate {} at {:g} Ma".format(plate_id, t)
            )
        )
    return {key: polygons for key, polygons in found.items() if polygons}


def moment(directory: Path, t: float, out: Path, progress=None) -> None:
    settings = phase.settings(directory)
    duration = float(settings["duration"])
    if not 0.0 <= t <= duration:
        raise ValueError(
            "{}: a moment lies between 0 and {:g} Ma, not at {:g} Ma".format(
                directory, duration, t
            )
        )
    drawn, plates, continents, poles, drawn_at, _ = drawn_phase(directory, settings)
    (out / "gplates").mkdir(parents=True, exist_ok=True)
    (out / "gplates" / "tectonics.json").write_text(
        json.dumps({**settings, "moment": t, "phase": directory.name}, indent=2) + "\n",
        encoding="utf-8",
    )
    present_plates = snapshot(plates, poles, duration, t, drawn_at)
    present_continents = snapshot(continents, poles, duration, t, drawn_at)
    (out / "reconstructed").mkdir(exist_ok=True)
    write_geojson(phase.snapshot(out, "plates", 0.0), present_plates.items())
    write_geojson(phase.snapshot(out, "continents", 0.0), present_continents.items())
    following = out / "next"
    following.mkdir(exist_ok=True)
    crust.write(
        directory,
        crust_at(directory, drawn, plates, continents, poles, drawn_at, t, progress),
        following,
    )
    grown, merged, _ = ridges.next_state(
        present_plates, present_continents, settings["polar_limit"]
    )
    write_geojson(following / "plates.geojson", grown.items())
    write_geojson(following / "continents.geojson", merged)
    (out / "reconstructed" / BUILT_BY).write_text(
        json.dumps({"orogen": version()}) + "\n", encoding="utf-8"
    )


def drawn_phase(directory: Path, settings: dict) -> tuple:
    inputs = directory / "gplates"
    drawn = [
        (
            item["properties"]["PLATEID1"],
            item["properties"].get("NAME"),
            drawn_shape(item["geometry"]),
            item["properties"].get("FIDS", []),
        )
        for item in read(inputs / "plates.geojson")
    ]
    drawn, sliver_overlap, sliver_gap = tiling.without_slivers(
        drawn, settings["polar_limit"]
    )
    plates = [
        ((plate_id, name), rotation.pieces(geometry))
        for plate_id, name, geometry, _ in drawn
    ]
    continents = [
        (key, rotation.pieces(MultiPolygon(polygons)))
        for key, polygons in split_continents(
            [(plate_id, geometry) for plate_id, _, geometry, _ in drawn],
            read(inputs / "continents.geojson"),
        )
    ]
    poles = {
        plate["plate_id"]: (plate["pole"]["lat"], plate["pole"]["lon"], plate["angle"])
        for plate in settings["plates"]
    }
    duration = settings["duration"]
    drawn_at = 0.0 if settings.get("drawn") == DRAWN_AT_END else duration
    return drawn, plates, continents, poles, drawn_at, (sliver_overlap, sliver_gap)


def crust_at(directory, drawn, plates, continents, poles, drawn_at, t, progress):
    duration = phase.settings(directory)["duration"]
    if drawn_at == duration:
        land = unary_union(
            [
                drawn_shape(item["geometry"])
                for item in read(directory / "gplates" / "continents.geojson")
            ]
        )
        return crust.simulate(
            directory,
            [(plate_id, geometry) for plate_id, _, geometry, _ in drawn],
            land,
            poles,
            progress,
            until=t,
        )
    held = [
        (plate_id, unary_union(polygons))
        for (plate_id, _), polygons in snapshot(
            continents, poles, duration, duration, drawn_at
        ).items()
        if plate_id
    ]
    return crust.simulate(
        directory,
        [
            (plate_id, unary_union(polygons))
            for (plate_id, _), polygons in snapshot(
                plates, poles, duration, duration, drawn_at
            ).items()
        ],
        unary_union([geometry for _, geometry in held]),
        poles,
        progress,
        held,
        until=t,
    )


def stage(t, drawn_at) -> str:
    return "as drawn ({:g} Ma)".format(t) if t == drawn_at else "at {:g} Ma".format(t)


def drawn_shape(geometry):
    cleaned = tiling.cleaned(shape(geometry).buffer(0), rotation.JOIN_GRID)
    return rotation.folded(cleaned)


def repaired(geometry: dict) -> tuple:
    original = shape(geometry)
    reason = None if original.is_valid else shapely.is_valid_reason(original)
    valid = shapely.make_valid(original) if reason else original
    kept = MultiPolygon(tiling.parts(tiling.cleaned(valid, rotation.JOIN_GRID)))
    change = (kept.area - valid.area) / valid.area if valid.area else 0.0
    return mapping(kept), reason, change


def drawn_report(plates: list, polar_limit) -> dict:
    drawn = [
        (
            plate_id,
            name,
            drawn_shape({"type": "MultiPolygon", "coordinates": polygons}),
            fids,
        )
        for plate_id, name, polygons, fids in plates
    ]
    drawn, sliver_overlap, sliver_gap = tiling.without_slivers(drawn, polar_limit)
    overlap, gap = tiling.tiling({plate_id: [s] for plate_id, _, s, _ in drawn})
    return {
        "sliver_overlap": sliver_overlap,
        "sliver_gap": sliver_gap,
        "overlap": overlap,
        "gap": gap,
        "problems": tiling.drawing_problems(drawn, polar_limit),
    }


def read(path: Path) -> list:
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def split_continents(plates: list, continents: list) -> list:
    out, stranded = [], 0
    everywhere = ridges.polygonal(unary_union([geometry for _, geometry in plates]))
    for item in continents:
        land = drawn_shape(item["geometry"])
        name = item["properties"].get("NAME")
        riding = item["properties"].get("PLATEID1")
        if riding in dict(plates):
            out.append(((riding, name), tiling.parts(land)))
            continue
        for plate_id, plate in plates:
            pieces = tiling.parts(land.intersection(plate))
            if pieces:
                out.append(((plate_id, name), pieces))
        rest = tiling.parts(
            ridges.polygonal(land).difference(everywhere, grid_size=rotation.JOIN_GRID)
        )
        if rest:
            stranded += len(rest)
            out.append(((0, name), rest))
    if stranded:
        print(
            "warning: {} continent part(s) lie on no plate and stay fixed; "
            "make the plates tile the globe".format(stranded),
            file=sys.stderr,
        )
    return out


def times(duration, step) -> list:
    values, t = [], duration
    while t > 1e-9:
        values.append(t)
        t -= step
    return values + [0.0]


def write_geojson(path: Path, pieces) -> None:
    features = [
        {
            "type": "Feature",
            "properties": {"PLATEID1": plate_id, "NAME": name},
            "geometry": mapping(MultiPolygon(polygons)),
        }
        for (plate_id, name), polygons in pieces
    ]
    path.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}),
        encoding="utf-8",
    )
