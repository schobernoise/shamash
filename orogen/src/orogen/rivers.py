import math

import numpy

SECONDS_PER_YEAR = 365.25 * 86400
POLE_GAP, POLE_LATITUDE = 90, 85


# Stream order after Strahler 1957, https://doi.org/10.1029/TR038i006p00913
def strahler(
    channel: numpy.ndarray, receiver: numpy.ndarray, found: list
) -> numpy.ndarray:
    order = numpy.zeros(receiver.size, numpy.int32)
    highest = numpy.zeros(receiver.size, numpy.int32)
    reaching = numpy.zeros(receiver.size, numpy.int32)
    for cells in reversed(found[1:]):
        cells = cells[channel[cells]]
        order[cells] = numpy.where(
            reaching[cells] >= 2, highest[cells] + 1, numpy.maximum(highest[cells], 1)
        )
        downstream = receiver[cells]
        numpy.maximum.at(highest, downstream, order[cells])
        equal = order[cells] == highest[downstream]
        numpy.add.at(reaching, downstream[equal], 1)
    return order


def segments(channel, receiver, order, discharge, grid) -> list:
    lon, lat = (axis.ravel() for axis in grid.centres())
    cells = numpy.flatnonzero(channel)
    donors = numpy.bincount(
        receiver[cells][receiver[cells] != cells], minlength=receiver.size
    )
    starts = cells[(donors[cells] == 0) | (donors[cells] >= 2)]
    lines = []
    for start in starts.tolist():
        path, cell = [start], start
        while True:
            nxt = int(receiver[cell])
            if nxt == cell:
                break
            path.append(nxt)
            if not channel[nxt] or donors[nxt] >= 2:
                break
            cell = nxt
        if len(path) > 1:
            lines.append(
                (lon[path], lat[path], int(order[start]), float(discharge[path[-2]]))
            )
    return lines


def parts(lon: numpy.ndarray, lat: numpy.ndarray) -> list:
    breaks = numpy.flatnonzero(numpy.abs(numpy.diff(lon)) > 180) + 1
    pieces = [
        list(zip(x.tolist(), y.tolist()))
        for x, y in zip(numpy.split(lon, breaks), numpy.split(lat, breaks))
    ]
    for before, after in zip(pieces, pieces[1:]):
        (x0, y0), (x1, y1) = before[-1], after[0]
        gap = 360 - abs(x1 - x0)
        over_pole = y0 == y1 and abs(y0) > POLE_LATITUDE and gap >= POLE_GAP
        if gap > 0 and not over_pole:
            edge = math.copysign(180, x0)
            crossing = y0 + (180 - abs(x0)) / gap * (y1 - y0)
            before.append((edge, crossing))
            after.insert(0, (-edge, crossing))
    return [piece for piece in pieces if len(piece) > 1]


def geojson(lines: list) -> dict:
    features = []
    for lon, lat, order, discharge in lines:
        pieces = parts(lon, lat)
        if not pieces:
            continue
        geometry = (
            {"type": "LineString", "coordinates": pieces[0]}
            if len(pieces) == 1
            else {"type": "MultiLineString", "coordinates": pieces}
        )
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "order": order,
                    "discharge": round(discharge / SECONDS_PER_YEAR, 1),
                },
                "geometry": geometry,
            }
        )
    return {"type": "FeatureCollection", "features": features}
