"""A whole-globe grid in longitude and latitude, the one thing every
algorithm here shares: cell centres, polygons rasterised onto it, and the
ESRI ASCII grid it is written out as (GDAL and QGIS read it as is).

Row 0 is the northernmost, column 0 starts at -180 deg, as in an
equirectangular map image.
"""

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
