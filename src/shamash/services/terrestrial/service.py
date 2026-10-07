"""Anything that happens on a body's surface. Today: its coordinate reference system.

A CRS here is WKT2:2019 for a sphere the size of the body, in the shape PROJ
prints for the IAU 2015 planetary catalogue (`projinfo IAU_2015:49900`,
`:49910`, ...): "<Body> - Sphere / Ocentric", a "Reference Meridian" at 0,
planetocentric latitude, east-positive longitude, and the same METHOD and
PARAMETER names and ids for each projection. Copying that shape is what makes
the output read as any other planetary CRS to QGIS, GDAL and pyproj.

Two things it deliberately does not do:

- Carry an authority ID. An `ID["IAU",...]` would claim a code the IAU never
  issued; the REMARK says where the CRS came from instead.
- Tell PROJ which body this is. Neither WKT2 nor PROJJSON can, so PROJ guesses
  from the radius, and treats a sphere of roughly 6,330-6,423 km as Earth
  (PROJ 9.8.1): it will build a "ballpark" transform to WGS 84 for a fictional
  world that size. A world further from Earth's size is refused, as it should be.
"""

from __future__ import annotations

import shamash as sh

PROJECTIONS = (
    "geographic",
    "equirectangular",
    "north-polar",
    "south-polar",
    "sinusoidal",
    "mollweide",
    "transverse-mercator",
)


class _Bare(str):
    """A WKT enumeration value -- north, ellipsoidal -- written unquoted."""


_DEGREE = ("ANGLEUNIT", "degree", 0.0174532925199433)
_METRE = ("LENGTHUNIT", "metre", 1)
_UNITY = ("SCALEUNIT", "unity", 1)


def _parameter(name, value, unit, epsg_code):
    return ("PARAMETER", name, value, unit, ("ID", "EPSG", epsg_code))


def _conversion(projection: str, central_meridian: float):
    """CONVERSION for a projection, parameters as IAU 2015 has them in PROJ."""
    clon = _parameter("Longitude of natural origin", central_meridian, _DEGREE, 8802)
    false_origin = (
        _parameter("False easting", 0, _METRE, 8806),
        _parameter("False northing", 0, _METRE, 8807),
    )
    epsg, proj = ("ID", "EPSG"), ("ID", "PROJ")
    method_and_parameters = {
        "equirectangular": (
            "Equirectangular, clon = {:g}",
            ("METHOD", "Equidistant Cylindrical", (*epsg, 1028)),
            (_parameter("Latitude of 1st standard parallel", 0, _DEGREE, 8823), clon),
        ),
        "north-polar": (
            "North Polar",
            ("METHOD", "Polar Stereographic (variant A)", (*epsg, 9810)),
            (
                _parameter("Latitude of natural origin", 90, _DEGREE, 8801),
                clon,
                _parameter("Scale factor at natural origin", 1, _UNITY, 8805),
            ),
        ),
        "south-polar": (
            "South Polar",
            ("METHOD", "Polar Stereographic (variant A)", (*epsg, 9810)),
            (
                _parameter("Latitude of natural origin", -90, _DEGREE, 8801),
                clon,
                _parameter("Scale factor at natural origin", 1, _UNITY, 8805),
            ),
        ),
        "sinusoidal": (
            "Sinusoidal, clon = {:g}",
            ("METHOD", "Sinusoidal", (*proj, "SINUSOIDAL")),
            (clon,),
        ),
        "mollweide": (
            "Mollweide, clon = {:g}",
            ("METHOD", "Mollweide", (*proj, "MOLLWEIDE")),
            (clon,),
        ),
        "transverse-mercator": (
            "Transverse Mercator, clon = {:g}",
            ("METHOD", "Transverse Mercator", (*epsg, 9807)),
            (
                _parameter("Latitude of natural origin", 0, _DEGREE, 8801),
                clon,
                _parameter("Scale factor at natural origin", 1, _UNITY, 8805),
            ),
        ),
    }
    name, method, parameters = method_and_parameters[projection]
    return (
        "CONVERSION",
        name.format(central_meridian),
        method,
        *parameters,
        *false_origin,
    )


def _axis(name, direction, order, unit, meridian=None):
    qualifier = () if meridian is None else (("MERIDIAN", meridian, _DEGREE),)
    return ("AXIS", name, _Bare(direction), *qualifier, ("ORDER", order), unit)


def _projected_axes(projection: str):
    """Plain east/north, except at the poles, where IAU (like EPSG) points
    both axes along a meridian: south from the north pole, north from the
    south pole.
    """
    if projection == "north-polar":
        return (
            _axis("easting (X)", "south", 1, _METRE, meridian=90),
            _axis("northing (Y)", "south", 2, _METRE, meridian=180),
        )
    if projection == "south-polar":
        return (
            _axis("(E)", "north", 1, _METRE, meridian=90),
            _axis("(N)", "north", 2, _METRE, meridian=0),
        )
    return (_axis("(E)", "east", 1, _METRE), _axis("(N)", "north", 2, _METRE))


def _wkt(node, indent: int = 0) -> str:
    """Render a (KEYWORD, *args) tuple as WKT, laid out the way PROJ prints it.

    Scalars stay on the keyword's line; every nested node goes on a line of
    its own, one level deeper. Strings are quoted with WKT's doubled-quote
    escape; numbers go through repr(), so a radius keeps every digit.
    """
    keyword, *args = node
    pad = "\n" + " " * (indent + 4)
    parts = []
    for arg in args:
        if isinstance(arg, tuple):
            parts.append(pad + _wkt(arg, indent + 4))
        elif isinstance(arg, _Bare):
            parts.append(arg)
        elif isinstance(arg, str):
            parts.append('"{}"'.format(arg.replace('"', '""')))
        else:
            parts.append(repr(arg))
    return "{}[{}]".format(keyword, ",".join(parts))


def surface_types() -> list:
    """Entity types with a surface to map, i.e. that provide radius."""
    return sorted(
        name
        for name, cls in sh.models.ENTITY_TYPES.items()
        if sh.utils.provides(cls, "radius")
    )


class TerrestrialService:
    """What can be said about a body's surface. Read-only: it adds nothing to the world."""

    def crs(
        self,
        entity_id: str,
        projection: str = "geographic",
        central_meridian: float = 0.0,
    ) -> str:
        """WKT2:2019 for a sphere of the entity's radius.

        projection: one of PROJECTIONS; "geographic" is latitude/longitude.
        central_meridian: degrees, the projection's longitude of origin. The
            polar projections are centred on the pole and refuse anything
            but 0, rather than ignoring it.
        """
        if projection not in PROJECTIONS:
            raise sh.core.exceptions.InvalidProjectionError(
                "unknown projection {!r}, expected one of {}".format(
                    projection, PROJECTIONS
                ),
                projection,
                central_meridian,
                PROJECTIONS,
            )
        if projection.endswith("-polar") and central_meridian != 0:
            raise sh.core.exceptions.InvalidProjectionError(
                "{} is centred on the pole; it takes no central meridian "
                "(got {:g})".format(projection, central_meridian),
                projection,
                central_meridian,
                PROJECTIONS,
            )

        body = sh.god.summons(entity_id)
        cls = type(body)
        if not sh.utils.provides(cls, "radius"):
            raise sh.core.exceptions.NoSurfaceError(
                entity_id, cls.__name__, "put a CRS on", surface_types()
            )

        name = body.name or entity_id
        sphere = "{} - Sphere".format(name)
        datum = ("DATUM", sphere, ("ELLIPSOID", sphere, body.radius, 0, _METRE))
        meridian = ("PRIMEM", "Reference Meridian", 0, _DEGREE)
        geographic_name = "{} / Ocentric".format(sphere)
        remark = (
            "REMARK",
            "Sphere of the radius of {} '{}', generated by shamash-core {}. "
            "Not an IAU CRS.".format(cls.__name__, entity_id, sh.__version__),
        )

        if projection == "geographic":
            node = (
                "GEOGCRS",
                geographic_name,
                datum,
                meridian,
                ("CS", _Bare("ellipsoidal"), 2),
                _axis("geodetic latitude (Lat)", "north", 1, _DEGREE),
                _axis("geodetic longitude (Lon)", "east", 2, _DEGREE),
                remark,
            )
        else:
            conversion = _conversion(projection, central_meridian)
            node = (
                "PROJCRS",
                "{} / {}".format(geographic_name, conversion[1]),
                ("BASEGEOGCRS", geographic_name, datum, meridian),
                conversion,
                ("CS", _Bare("Cartesian"), 2),
                *_projected_axes(projection),
                remark,
            )
        return _wkt(node)
