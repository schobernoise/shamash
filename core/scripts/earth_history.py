import argparse
import json
import math
import shutil
import time
from pathlib import Path

import numpy
import pygplates
import shapely
from orogen import motion, reconstruction, ridges, tiling

STEP = 5
SPAN = 250
POLAR_LIMIT = 89.99
DENSIFY = 1.0
COAST_TOLERANCE = 0.05
SMALLEST_ISLAND = 0.1
COASTLINES = "StaticGeometries/Coastlines/Global_coastlines_2019_v1_low_res.shp"
wrapper = pygplates.DateLineWrapper()


def lonlat(polygons):
    parts = []
    for polygon in polygons:
        for wrapped in wrapper.wrap(polygon):
            ring = [
                (p.get_longitude(), p.get_latitude())
                for p in wrapped.get_exterior_points()
            ]
            parts.append(shapely.make_valid(shapely.Polygon(ring)))
    joined = shapely.segmentize(shapely.union_all(parts), DENSIFY)
    return shapely.MultiPolygon(tiling.parts(joined))


def without_overlaps(plates):
    kept, taken = {}, shapely.Polygon()
    for key in sorted(plates, key=lambda key: plates[key].area):
        parts = tiling.parts(plates[key].difference(taken))
        if parts:
            kept[key] = shapely.MultiPolygon(parts)
        taken = taken.union(plates[key])
    return kept


# Müller et al. 2019, https://doi.org/10.1029/2018TC005462: its topologies resolved into plates.
def resolved_plates(rotations, topologies, t):
    boundaries = []
    pygplates.resolve_topologies(
        topologies,
        rotations,
        boundaries,
        t,
        resolve_topology_types=pygplates.ResolveTopologyType.boundary,
    )
    found = {}
    for boundary in boundaries:
        plate_id = boundary.get_feature().get_reconstruction_plate_id()
        found.setdefault(plate_id, []).append(boundary.get_resolved_boundary())
    return without_overlaps(
        {(plate_id, None): lonlat(polygons) for plate_id, polygons in found.items()}
    )


def continents(model, rotations, t):
    reconstructed = []
    pygplates.reconstruct(str(model / COASTLINES), rotations, reconstructed, t)
    land = lonlat([r.get_reconstructed_geometry() for r in reconstructed])
    land = land.intersection(tiling.drawn_world(POLAR_LIMIT))
    kept = [
        part.simplify(COAST_TOLERANCE)
        for part in land.geoms
        if part.area >= SMALLEST_ISLAND
    ]
    return shapely.MultiPolygon(
        tiling.parts(shapely.make_valid(shapely.MultiPolygon(kept)))
    )


def stage_pole(rotations, plate_id, t_start, t_end):
    stage = rotations.get_rotation(t_end, plate_id, t_start)
    if stage.represents_identity_rotation():
        return 90.0, 0.0, 0.0
    return stage.get_lat_lon_euler_pole_and_angle_degrees()


def summary(plate_id, lat, lon, angle, radius):
    return {
        "plate_id": plate_id,
        "name": None,
        "pole": {"lat": lat, "lon": lon},
        "angle": angle,
        "rate": angle / STEP,
        "max_speed_mm_per_year": radius * math.radians(angle) / (STEP * 1e6) * 1000,
    }


def seed_motion(polygons, lat, lon, angle, radius):
    omega = motion.unit(lon, lat) * math.radians(angle) / STEP
    rings = [
        [numpy.asarray(polygon.exterior.coords)]
        + [numpy.asarray(hole.coords) for hole in polygon.interiors]
        for polygon in polygons.geoms
    ]
    return motion.attributes(omega, motion.centre(rings), radius)


def rotation_lines(poles):
    lines = []
    for plate_id, (lat, lon, angle) in sorted(poles.items()):
        lines.append(
            "{} 0.0 {:.6f} {:.6f} 0.0 000 !{}".format(plate_id, lat, lon, plate_id)
        )
        lines.append(
            "{} {} {:.6f} {:.6f} {:.6f} 000 !{}".format(
                plate_id, float(STEP), lat, lon, -angle, plate_id
            )
        )
    return "\n".join(lines) + "\n"


def write_seed(seed, plates, land, poles, radius):
    seed.mkdir(parents=True, exist_ok=True)
    features = [
        {
            "type": "Feature",
            "properties": {
                "PLATEID1": plate_id,
                "NAME": None,
                **seed_motion(polygons, *poles[plate_id], radius),
            },
            "geometry": shapely.geometry.mapping(polygons),
        }
        for (plate_id, _), polygons in plates.items()
    ]
    (seed / "plates.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}),
        encoding="utf-8",
    )
    reconstruction.write_geojson(
        seed / "continents.geojson", [((None, "land"), land.geoms)]
    )


def write_inputs(inputs, plates, land, poles, radius):
    inputs.mkdir(parents=True)
    reconstruction.write_geojson(inputs / "plates.geojson", plates.items())
    reconstruction.write_geojson(
        inputs / "continents.geojson", [((None, "land"), land.geoms)]
    )
    (inputs / "rotations.rot").write_text(rotation_lines(poles), encoding="utf-8")
    settings = {
        "body": "earth",
        "name": "Earth",
        "radius": radius,
        "duration": float(STEP),
        "step": float(STEP),
        "resolution": 1.0,
        "polar_limit": POLAR_LIMIT,
        "drawn": reconstruction.DRAWN_AT_END,
        "reconstructed": "../reconstructed",
        "next": "../next",
        "plates": [
            summary(plate_id, *poles[plate_id], radius) for plate_id in sorted(poles)
        ],
    }
    (inputs / "tectonics.json").write_text(json.dumps(settings), encoding="utf-8")


def snapshot(model, rotations, topologies, t_end, directory, previous, radius):
    plates, network_share = ridges.ridged(
        resolved_plates(rotations, topologies, t_end), POLAR_LIMIT
    )
    plates = {key: shapely.MultiPolygon(parts) for key, parts in plates.items()}
    land = continents(model, rotations, t_end)
    poles = {
        plate_id: stage_pole(rotations, plate_id, t_end + STEP, t_end)
        for plate_id, _ in plates
    }
    write_inputs(directory / "gplates", plates, land, poles, radius)
    write_seed(directory / "seed", plates, land, poles, radius)
    if previous:
        shutil.copy(previous / "next" / "crust.npz", directory / "seed" / "crust.npz")
    started = time.perf_counter()
    reconstruction.build(directory)
    return {
        "snapshot": directory.name,
        "ends_ma": t_end,
        "plates": len(plates),
        "networks_shared": round(network_share, 4),
        "seconds": round(time.perf_counter() - started, 1),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Turn Müller et al. 2019's plate model into orogen snapshots of "
        "Earth, one per 5 Myr from 250 Ma, named after the star's age at their end."
    )
    parser.add_argument("model", type=Path, help="the unpacked model's folder")
    parser.add_argument("out", type=Path, help="the tectonics folder to write into")
    parser.add_argument("--star-age", type=float, required=True, help="Gyr")
    parser.add_argument("--radius", type=float, required=True, help="m")
    parser.add_argument("--snapshots", type=int, help="only the first N")
    args = parser.parse_args()
    rotations = pygplates.RotationModel(
        [str(p) for p in sorted(args.model.glob("*.rot"))]
    )
    topologies = [
        pygplates.FeatureCollection(str(p)) for p in sorted(args.model.glob("*.gpml"))
    ]
    args.out.mkdir(parents=True, exist_ok=True)
    previous = None
    for t_end in range(SPAN - STEP, -1, -STEP)[: args.snapshots]:
        years = round(args.star_age * 1e9 - t_end * 1e6)
        directory = args.out / "earth-{}".format(years)
        if directory.exists():
            raise SystemExit("{} exists already".format(directory))
        report = snapshot(
            args.model, rotations, topologies, t_end, directory, previous, args.radius
        )
        print("SNAPSHOT", json.dumps(report), flush=True)
        previous = directory


if __name__ == "__main__":
    main()
