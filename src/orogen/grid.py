"""A whole-globe grid in longitude and latitude, the one thing every
algorithm here shares: cell centres, polygons rasterised onto it, and the
ESRI ASCII grid it is written out as (GDAL and QGIS read it as is).

Row 0 is the northernmost, column 0 starts at -180 deg, as in an
equirectangular map image.
"""

import math
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy
import shapely

NODATA = -9999.0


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
        """(lon, lat) of every cell centre, each an array of shape (height, width)."""
        lon = -180 + self.resolution * (numpy.arange(self.width) + 0.5)
        lat = 90 - self.resolution * (numpy.arange(self.height) + 0.5)
        return numpy.meshgrid(lon, lat)

    def rasterise(self, geometry) -> numpy.ndarray:
        """Whether each cell centre lies inside the geometry."""
        shapely.prepare(geometry)
        return shapely.contains_xy(geometry, *self.centres())

    def at(self, values: numpy.ndarray, lon: float, lat: float):
        """The value of the cell holding (lon, lat)."""
        column = min(int((lon + 180) / self.resolution), self.width - 1)
        row = min(int((90 - lat) / self.resolution), self.height - 1)
        return values[row, column]

    def nearest(self, lon, lat, radius_km: float, reach_km: float) -> tuple:
        """For every cell, the nearest of a set of points: (cell indices into
        the flattened grid, point indices, km on the sphere), cells beyond
        reach_km left out. Points are repeated 360 deg east and west so a
        cell finds one across the antimeridian; the nearest is picked in the
        lon/lat plane, its distance then measured on the sphere."""
        lon, lat = numpy.asarray(lon), numpy.asarray(lat)
        copies = numpy.concatenate([lon - 360, lon, lon + 360])
        tree = shapely.STRtree(shapely.points(copies, numpy.tile(lat, 3)))
        c_lon, c_lat = (axis.ravel() for axis in self.centres())
        (cell, hit), _ = tree.query_nearest(
            shapely.points(c_lon, c_lat),
            max_distance=reach_km / (radius_km * math.pi / 180),
            return_distance=True,
            all_matches=False,
        )
        point = hit % len(lon)
        km = great_circle(c_lon[cell], c_lat[cell], lon[point], lat[point], radius_km)
        return cell, point, km

    def write_png16(self, path: Path, values: numpy.ndarray, low: float, high: float):
        """values as a 16-bit greyscale PNG, low as black and high as white."""
        grey = numpy.round((numpy.clip(values, low, high) - low) / (high - low) * 65535)
        self._write_png(path, grey.astype(">u2"), 16)

    def write_png8(self, path: Path, values: numpy.ndarray, low: float, high: float):
        """values as an 8-bit greyscale PNG, low as black and high as white,
        rounded away from sea level: up above 0 m, down at or below, so no
        land turns to sea or sea to land. The 8-bit form a drawing program
        reproduces exactly; Inkscape rounds a 16-bit one with a bias."""
        step = (numpy.clip(values, low, high) - low) / (high - low) * 255
        grey = numpy.where(values > 0, numpy.ceil(step), numpy.floor(step))
        self._write_png(path, numpy.clip(grey, 0, 255).astype(numpy.uint8), 8)

    def _write_png(self, path: Path, grey: numpy.ndarray, depth: int):
        rows = grey.reshape(self.height, -1)
        raw = b"".join(b"\x00" + row.tobytes() for row in rows)

        def chunk(kind, data):
            return (
                struct.pack(">I", len(data))
                + kind
                + data
                + struct.pack(">I", zlib.crc32(kind + data))
            )

        header = struct.pack(">IIBBBBB", self.width, self.height, depth, 0, 0, 0, 0)
        path.write_bytes(
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 6))
            + chunk(b"IEND", b"")
        )
        print("wrote", path)

    def write(self, path: Path, values: numpy.ndarray, crs_wkt: str | None = None):
        """values as an ESRI ASCII grid, NaN as NODATA, with the CRS beside it
        in a .prj when given."""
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


def read_png16(path: Path, low: float, high: float) -> numpy.ndarray:
    """The values a Grid wrote with write_png16, black as low and white as
    high. Only that form is read: 16-bit grey, unfiltered rows."""
    data, i, idat = Path(path).read_bytes(), 8, b""
    while i < len(data):
        length = struct.unpack(">I", data[i : i + 4])[0]
        kind, body = data[i + 4 : i + 8], data[i + 8 : i + 8 + length]
        if kind == b"IHDR":
            width, height, depth, colour = struct.unpack(">IIBB", body[:10])
            if (depth, colour) != (16, 0):
                raise ValueError("{}: not a 16-bit grey PNG".format(path))
        if kind == b"IDAT":
            idat += body
        i += 12 + length
    raw = numpy.frombuffer(zlib.decompress(idat), numpy.uint8).reshape(height, -1)
    if raw[:, 0].any():
        raise ValueError("{}: filtered rows; write_png16 writes none".format(path))
    grey = raw[:, 1:].copy().view(">u2").astype(float)
    return low + grey / 65535 * (high - low)


def great_circle(lon1, lat1, lon2, lat2, radius_km):
    """km between points, by the haversine formula."""
    lon1, lat1, lon2, lat2 = map(numpy.radians, (lon1, lat1, lon2, lat2))
    h = (
        numpy.sin((lat2 - lat1) / 2) ** 2
        + numpy.cos(lat1) * numpy.cos(lat2) * numpy.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * radius_km * numpy.arcsin(numpy.sqrt(numpy.minimum(h, 1.0)))
