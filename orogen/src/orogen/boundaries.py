import dataclasses
import json
import math
from collections import Counter
from dataclasses import dataclass

import numpy
import shapely

from orogen import phase

SPACING = 0.5

SIDE = 1.5

STILL = 1.0

DOMINANT = 0.5

KIND_WINDOW = 3
SHORTENING_WINDOW = 5


@dataclass(frozen=True)
class Sample:
    lon: float
    lat: float
    normal: tuple
    kind: str
    closing: float
    sliding: float
    shortening: float


def angular_velocities(settings: dict) -> dict:
    return {
        plate["plate_id"]: math.radians(plate["rate"])
        * unit(plate["pole"]["lon"], plate["pole"]["lat"])
        for plate in settings["plates"]
    }


def unit(lon, lat) -> numpy.ndarray:
    lon, lat = math.radians(lon), math.radians(lat)
    return numpy.array(
        [math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)]
    )


def local_velocity(omega, lon, lat, radius_km) -> numpy.ndarray:
    v = radius_km * numpy.cross(omega, unit(lon, lat))
    east = numpy.array([-math.sin(math.radians(lon)), math.cos(math.radians(lon)), 0])
    north = numpy.cross(unit(lon, lat), east)
    return numpy.array([v @ east, v @ north])


def classify(directory, age_at, land=None) -> list:
    settings = phase.settings(directory)
    omega = angular_velocities(settings)
    radius = settings["radius"] / 1000
    duration = float(settings["duration"])
    plates = phase.plates(directory / "next" / "plates.geojson")
    if land is None:
        land = phase.present_land(directory)
    shapely.prepare(land)
    samples = []
    ids = sorted(plates)
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            shared = plates[a].boundary.intersection(plates[b].buffer(1e-6))
            lines = [
                part
                for part in shapely.get_parts(shared)
                if part.geom_type == "LineString"
            ]
            for line in shapely.get_parts(
                shapely.line_merge(shapely.multilinestrings(lines))
            ):
                if line.length < SPACING / 2:
                    continue
                described = []
                for point, tangent in along(line):
                    lon, lat, normal, closing, sliding = sample(
                        point, tangent, a, b, plates, omega, radius
                    )
                    described.append(
                        describe(
                            lon, lat, normal, closing, sliding, land, duration, age_at
                        )
                    )
                samples += smoothed(described)
    return samples


def smoothed(line: list) -> list:
    retyped = []
    for i, current in enumerate(line):
        near = range(max(0, i - KIND_WINDOW), min(len(line), i + KIND_WINDOW + 1))
        kind = Counter(line[j].kind for j in near).most_common(1)[0][0]
        model = line[
            min((j for j in near if line[j].kind == kind), key=lambda j: abs(j - i))
        ]
        retyped.append(dataclasses.replace(current, kind=kind, normal=model.normal))
    out = []
    for i, current in enumerate(retyped):
        span = retyped[max(0, i - SHORTENING_WINDOW) : i + SHORTENING_WINDOW + 1]
        east = sum(s.normal[0] for s in span)
        north = sum(s.normal[1] for s in span)
        flip = current.normal[0] * east + current.normal[1] * north < 0
        out.append(
            dataclasses.replace(
                current,
                normal=(
                    (-current.normal[0], -current.normal[1]) if flip else current.normal
                ),
                shortening=sum(s.shortening for s in span) / len(span),
            )
        )
    return out


def along(line):
    count = max(1, round(line.length / SPACING))
    for k in range(count):
        at = (k + 0.5) / count * line.length
        p = line.interpolate(at)
        ahead = line.interpolate(min(at + SPACING / 4, line.length))
        behind = line.interpolate(max(at - SPACING / 4, 0))
        east = (ahead.x - behind.x) * math.cos(math.radians(p.y))
        north = ahead.y - behind.y
        norm = math.hypot(east, north)
        if norm > 0:
            yield p, (east / norm, north / norm)


def sample(point, tangent, a, b, plates, omega, radius):
    normal = (tangent[1], -tangent[0])
    if not plates[b].contains(offset(point, normal, SIDE / 3)):
        normal = (-normal[0], -normal[1])
    relative = local_velocity(omega[a], point.x, point.y, radius) - local_velocity(
        omega[b], point.x, point.y, radius
    )
    closing = float(relative @ numpy.array(normal))
    sliding = float(relative @ numpy.array(tangent))
    return (point.x, point.y, normal, closing, sliding)


def offset(point, direction, degrees):
    lat = point.y + direction[1] * degrees
    lon = point.x + direction[0] * degrees / max(math.cos(math.radians(point.y)), 0.05)
    return shapely.Point((lon + 180) % 360 - 180, max(-89.9, min(89.9, lat)))


def describe(lon, lat, normal, closing, sliding, land, duration, age_at) -> Sample:
    p = shapely.Point(lon, lat)
    into_b = land.contains(offset(p, normal, SIDE))
    into_a = land.contains(offset(p, (-normal[0], -normal[1]), SIDE))
    if abs(closing) < STILL and abs(sliding) < STILL:
        kind = "still"
    elif closing >= DOMINANT * abs(sliding):
        if into_a and into_b:
            kind = "collision"
        elif into_a or into_b:
            kind = "subduction"
            if into_a:
                normal = (-normal[0], -normal[1])
        else:
            kind = "arc"
            age_a = age_at(offset(p, (-normal[0], -normal[1]), SIDE))
            age_b = age_at(offset(p, normal, SIDE))
            if age_b > age_a:
                normal = (-normal[0], -normal[1])
    elif -closing >= DOMINANT * abs(sliding):
        kind = "rift" if into_a or into_b else "ridge"
    else:
        kind = "transform"
    return Sample(
        lon,
        lat,
        normal,
        kind,
        closing,
        sliding,
        closing * duration if closing > 0 else 0.0,
    )


def write(path, samples):
    features = [
        {
            "type": "Feature",
            "properties": {
                "kind": s.kind,
                "closing": round(s.closing, 2),
                "sliding": round(s.sliding, 2),
                "shortening_km": round(s.shortening),
                "normal_east": round(s.normal[0], 3),
                "normal_north": round(s.normal[1], 3),
            },
            "geometry": {"type": "Point", "coordinates": [s.lon, s.lat]},
        }
        for s in samples
    ]
    path.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}),
        encoding="utf-8",
    )
    print("wrote", path)
