import json
import math
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy
import shapely
import shapely.geometry
from PIL import Image, PngImagePlugin
from scipy.spatial import cKDTree

from orogen import rotation

NODATA = -9999.0
AREA_TAPER = 50.0
WORKERS = os.process_cpu_count() or 1


def threaded(function, items, size: int) -> list:
    parts = [
        items[start : start + size] for start in range(0, max(len(items), 1), size)
    ]
    with ThreadPoolExecutor(WORKERS) as pool:
        return list(pool.map(function, parts))


def nearest_index(from_lon, from_lat, lon, lat) -> numpy.ndarray:
    tree = cKDTree(rotation.unit(from_lon, from_lat))
    return tree.query(rotation.unit(lon, lat), workers=-1)[1]


@dataclass(frozen=True)
class Grid:
    resolution: float

    @property
    def width(self) -> int:
        return round(360 / self.resolution)

    @property
    def height(self) -> int:
        return round(180 / self.resolution)

    def centres(self) -> tuple:
        lon = -180 + self.resolution * (numpy.arange(self.width) + 0.5)
        lat = 90 - self.resolution * (numpy.arange(self.height) + 0.5)
        return numpy.meshgrid(lon, lat)

    def rasterise(self, geometry) -> numpy.ndarray:
        shapely.prepare(geometry)
        return shapely.contains_xy(geometry, *self.centres())

    def area_weight(self, polygons: list, radius: float) -> numpy.ndarray:
        inside = self.rasterise(area_shape(polygons)).astype(float)
        cell_km = radius / 1000 * math.radians(self.resolution)
        half = max(1, round(AREA_TAPER / cell_km))
        return numpy.clip(2 * box_mean(inside, half) - 1, 0, 1)

    def cell_boxes(self, cells: numpy.ndarray) -> numpy.ndarray:
        rows, cols = numpy.divmod(cells, self.width)
        return shapely.box(
            -180 + self.resolution * cols,
            90 - self.resolution * (rows + 1),
            -180 + self.resolution * (cols + 1),
            90 - self.resolution * rows,
        )

    def at(self, values: numpy.ndarray, lon: float, lat: float):
        column = min(int((lon + 180) / self.resolution), self.width - 1)
        row = min(int((90 - lat) / self.resolution), self.height - 1)
        return values[row, column]

    def nearest(self, lon, lat, radius_km: float, reach_km: float, among=None) -> tuple:
        lon, lat = numpy.asarray(lon), numpy.asarray(lat)
        cells = numpy.arange(self.width * self.height) if among is None else among
        if len(lon) == 0:
            return cells[:0], numpy.empty(0, int), numpy.empty(0)
        c_lon, c_lat = (axis.ravel()[cells] for axis in self.centres())
        point = nearest_index(lon, lat, c_lon, c_lat)
        km = great_circle(c_lon, c_lat, lon[point], lat[point], radius_km)
        near = km <= reach_km
        return cells[near], point[near], km[near]

    def write_png16(self, path: Path, values: numpy.ndarray, low: float, high: float):
        grey = numpy.round((numpy.clip(values, low, high) - low) / (high - low) * 65535)
        self._write_png(path, grey.astype(">u2"), 16)

    def write_png8(self, path: Path, values: numpy.ndarray, low: float, high: float):
        self.write_grey8(path, self.png8_grey(values, low, high))

    def png8_grey(self, values: numpy.ndarray, low: float, high: float):
        step = (numpy.clip(values, low, high) - low) / (high - low) * 255
        grey = numpy.where(values > 0, numpy.ceil(step), numpy.floor(step))
        return numpy.clip(grey, 0, 255).astype(numpy.uint8)

    def write_grey8(self, path: Path, grey: numpy.ndarray):
        self._write_png(path, grey, 8)

    def _write_png(self, path: Path, grey: numpy.ndarray, depth: int):
        rows = grey.reshape(self.height, -1)
        write_png(path, rows, rows.shape[1], depth, 0)

    def cell_areas(self, radius: float) -> numpy.ndarray:
        edges = numpy.radians(90 - self.resolution * numpy.arange(self.height + 1))
        band = numpy.sin(edges[:-1]) - numpy.sin(edges[1:])
        return (radius**2 * numpy.radians(self.resolution) * band)[:, None]

    def ringed(self, values: numpy.ndarray) -> numpy.ndarray:
        half = self.width // 2
        north, south = (
            numpy.roll(values[r : r + 1], -half, 1) for r in (0, self.height - 1)
        )
        return numpy.pad(numpy.vstack([north, values, south]), ((0, 0), (1, 1)), "wrap")

    def neighbour(self, dr: int, dc: int, cells=None) -> numpy.ndarray:
        cells = numpy.arange(self.width * self.height) if cells is None else cells
        rows, cols = numpy.divmod(cells, self.width)
        rows, cols = rows + dr, cols + dc
        over = (rows < 0) | (rows >= self.height)
        rows = numpy.clip(rows, 0, self.height - 1)
        cols = numpy.where(over, cols + self.width // 2, cols) % self.width
        return rows * self.width + cols

    def step_length(self, dr: int, dc: int) -> numpy.ndarray:
        lat = numpy.radians(90 - self.resolution * (numpy.arange(self.height) + 0.5))
        return numpy.hypot(dc * numpy.cos(lat), dr)[:, None]

    def write(self, path: Path, values: numpy.ndarray, crs_wkt: str | None = None):
        header = (
            "ncols {}\nnrows {}\nxllcorner -180\nyllcorner -90\n"
            "cellsize {}\nNODATA_value {}\n".format(
                self.width, self.height, self.resolution, NODATA
            )
        )
        with path.open("w", encoding="utf-8") as out:
            out.write(header)
            numpy.savetxt(out, numpy.where(numpy.isnan(values), NODATA, values), "%.6g")
        if crs_wkt:
            path.with_suffix(".prj").write_text(crs_wkt, encoding="utf-8")
        print("wrote", path)


PNG_MODES = {(8, 0): ("L",), (16, 0): ("I;16B", "I;16"), (8, 6): ("RGBA",)}


def write_png(path: Path, rows: numpy.ndarray, width: int, depth: int, colour: int):
    mode = PNG_MODES[(depth, colour)][0]
    image = Image.frombytes(
        mode, (width, len(rows)), numpy.ascontiguousarray(rows).tobytes()
    )
    image.save(path, "PNG", compress_level=3)
    print("wrote", path)


def write_rgba(path: Path, rgba: numpy.ndarray):
    write_png(
        path, rgba.reshape(rgba.shape[0], -1).astype(numpy.uint8), rgba.shape[1], 8, 6
    )


def read_asc(path: Path) -> tuple:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    header = {
        key.lower(): float(value) for key, value in (line.split() for line in lines[:6])
    }
    values = numpy.loadtxt(lines[6:])
    return (
        numpy.where(values == header["nodata_value"], numpy.nan, values),
        header["cellsize"],
    )


def opened_without_size_limit(path: Path):
    return PngImagePlugin.PngImageFile(path)


def read_png_rows(path: Path, depth: int, colour: int) -> numpy.ndarray:
    try:
        image = opened_without_size_limit(path)
    except SyntaxError as error:
        raise ValueError("{}: not a PNG ({})".format(path, error)) from error
    with image:
        if image.mode not in PNG_MODES[(depth, colour)]:
            raise ValueError(
                "{}: not a {}-bit PNG of colour type {}".format(path, depth, colour)
            )
        values = numpy.asarray(image)
    if depth == 16:
        values = values.astype(">u2").view(numpy.uint8)
    return values.reshape(values.shape[0], -1)


def read_png16(path: Path, low: float, high: float) -> numpy.ndarray:
    grey = read_png_rows(path, 16, 0).view(">u2").astype(float)
    return low + grey / 65535 * (high - low)


def read_png16_at(path: Path, low: float, high: float, lon: float, lat: float) -> float:
    with opened_without_size_limit(path) as image:
        cols, rows = image.size
        col = min(int((lon + 180) / 360 * cols), cols - 1)
        row = min(int((90 - lat) / 180 * rows), rows - 1)
        return low + image.getpixel((col, row)) / 65535 * (high - low)


def read_png8(path: Path) -> numpy.ndarray:
    return read_png_rows(path, 8, 0)


def read_rgba(path: Path) -> numpy.ndarray:
    rows = read_png_rows(path, 8, 6)
    return rows.reshape(rows.shape[0], -1, 4)


def area_shape(polygons: list):
    return shapely.union_all(
        [shapely.Polygon(rings[0], rings[1:]) for rings in polygons]
    )


def equal_area_km2(geometry, radius: float) -> float:
    projected = shapely.transform(
        geometry,
        lambda xy: numpy.column_stack(
            [numpy.radians(xy[:, 0]), numpy.sin(numpy.radians(xy[:, 1]))]
        )
        * radius,
    )
    return float(projected.area) / 1e6


def on_one_side(features: list, shape, inside: bool) -> list:
    shapely.prepare(shape)
    kept = []
    for feature in features:
        geometry = shapely.geometry.shape(feature["geometry"])
        if not shape.intersects(geometry) or shape.touches(geometry):
            if not inside:
                kept.append((feature, False))
            continue
        if shape.covers(geometry):
            if inside:
                kept.append((feature, False))
            continue
        part = geometry.intersection(shape) if inside else geometry.difference(shape)
        kind = geometry.geom_type.removeprefix("Multi")
        pieces = [
            piece
            for piece in shapely.get_parts(part)
            if piece.geom_type == kind and not piece.is_empty
        ]
        if pieces:
            joined = pieces[0] if len(pieces) == 1 else shapely.union_all(pieces)
            kept.append(
                ({**feature, "geometry": shapely.geometry.mapping(joined)}, True)
            )
    return kept


def previous_features(path: Path) -> list:
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def box_mean(values: numpy.ndarray, half: int) -> numpy.ndarray:
    span = 2 * half + 1
    summed = numpy.cumsum(numpy.pad(values, ((0, 0), (half + 1, half)), "wrap"), axis=1)
    values = (summed[:, span:] - summed[:, :-span]) / span
    summed = numpy.cumsum(numpy.pad(values, ((half + 1, half), (0, 0)), "edge"), axis=0)
    return (summed[span:] - summed[:-span]) / span


def great_circle(lon1, lat1, lon2, lat2, radius_km):
    lon1, lat1, lon2, lat2 = map(numpy.radians, (lon1, lat1, lon2, lat2))
    h = (
        numpy.sin((lat2 - lat1) / 2) ** 2
        + numpy.cos(lat1) * numpy.cos(lat2) * numpy.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * radius_km * numpy.arcsin(numpy.sqrt(numpy.minimum(h, 1.0)))
