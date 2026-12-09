import json
import sys
from pathlib import Path

import numpy
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from orogen.koppen import CLASSES, coarsened

REFERENCE = Path(__file__).resolve().parent.parent / "downloads" / "koppen"
BECK = REFERENCE / "Beck_KG_V1_present_0p5.tif"
BECK_RESOLUTION = 0.5
MERGED = {31: 3}
NODATA = -9999.0
NAMES = {code: name for code, name, _ in CLASSES}
PLACES = {
    "Mumbai": (19.08, 72.88),
    "Kolkata": (22.57, 88.36),
    "Darwin": (-12.46, 130.84),
    "Manaus": (-3.12, -60.02),
    "Tamanrasset": (22.79, 5.53),
    "Cairo": (30.04, 31.24),
    "London": (51.51, -0.13),
    "Yakutsk": (62.03, 129.73),
}


def ascii_grid(path: Path) -> tuple:
    header = {}
    with path.open() as stream:
        for _ in range(6):
            key, value = stream.readline().split()
            header[key.lower()] = float(value)
        values = numpy.loadtxt(stream)
    return numpy.where(values == NODATA, numpy.nan, values), header["cellsize"]


def majority(resolution: float, width: int, height: int) -> numpy.ndarray:
    fine = numpy.array(Image.open(BECK))
    rows, cols = fine.shape
    lat = 90 - BECK_RESOLUTION * (numpy.arange(rows) + 0.5)
    row = numpy.minimum(((90 - lat) / resolution).astype(int), height - 1)
    col = numpy.minimum(
        (numpy.arange(cols) * BECK_RESOLUTION / resolution).astype(int), width - 1
    )
    index = (row[:, None] * width + col[None, :]).ravel()
    weight = numpy.repeat(numpy.cos(numpy.radians(lat)), cols)
    classes = fine.ravel()
    votes = numpy.zeros((len(CLASSES) + 1, width * height))
    for code in range(1, len(CLASSES) + 1):
        votes[code] = numpy.bincount(
            index, weight * (classes == code), width * height
        )
    winner = votes.argmax(axis=0).astype(float)
    return numpy.where(votes.max(axis=0) > 0, winner, numpy.nan).reshape(height, width)


def main_class(codes) -> numpy.ndarray:
    letters = numpy.full(codes.shape, "", dtype="<U1")
    for code, name, _ in CLASSES:
        letters[codes == code] = name[0]
    return letters


def agreement(model, reference, weights, picked) -> float:
    return (weights * (picked & (model == reference))).sum() / (weights * picked).sum()


def at(field, lat: float, lon: float, resolution: float):
    row = min(int((90 - lat) / resolution), field.shape[0] - 1)
    col = min(int((lon + 180) / resolution), field.shape[1] - 1)
    return field[row, col]


def bearing(arrows: dict, lat: float, lon: float) -> str:
    best, found = None, None
    for feature in arrows["features"]:
        (x0, y0), (x1, y1) = feature["geometry"]["coordinates"][:2]
        distance = (x0 - lon) ** 2 + (y0 - lat) ** 2
        if best is None or distance < best:
            best, found = distance, (x1 - x0, y1 - y0)
    if found is None:
        return "none"
    degrees = numpy.degrees(numpy.arctan2(found[0], found[1])) % 360
    points = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    return "{:>3.0f} {:<2} to".format(degrees, points[int((degrees + 22.5) % 360 // 45)])


def main(out: Path) -> None:
    rain, resolution = ascii_grid(out / "precipitation_mm.asc")
    model = coarsened(ascii_grid(out / "koppen.asc")[0], *rain.shape)
    for code, into in MERGED.items():
        model = numpy.where(model == code, into, model)
    height, width = model.shape
    reference = majority(resolution, width, height)
    lat = 90 - resolution * (numpy.arange(height) + 0.5)
    weights = numpy.repeat(numpy.cos(numpy.radians(lat))[:, None], width, axis=1)

    both = ~numpy.isnan(model) & ~numpy.isnan(reference)
    groups, reference_groups = main_class(model), main_class(reference)
    print("Koppen agreement with Beck et al. 2018, {:g} deg, land only,".format(resolution))
    print("on {:.0f} weighted cells, {:.1%} of the globe".format(
        (weights * both).sum(), (weights * both).sum() / weights.sum()))
    flat = numpy.ones_like(weights)
    print("  main class  {:.1%} by area, {:.1%} per cell".format(
        agreement(groups, reference_groups, weights, both),
        agreement(groups, reference_groups, flat, both)))
    print("  exact class {:.1%} by area, {:.1%} per cell".format(
        agreement(model, reference, weights, both),
        agreement(model, reference, flat, both)))
    print("  by reference main class:")
    for group in "ABCDE":
        picked = both & (reference_groups == group)
        if picked.any():
            print("    {}  {:.1%} main, {:.1%} exact, of {:.0f}".format(
                group,
                agreement(groups, reference_groups, weights, picked),
                agreement(model, reference, weights, picked),
                (weights * picked).sum()))

    mean, _ = ascii_grid(out / "temperature_mean_c.asc")
    warm, _ = ascii_grid(out / "temperature_warmest_c.asc")
    cold, _ = ascii_grid(out / "temperature_coldest_c.asc")
    summer = json.loads((out / "winds_northern_summer.geojson").read_text())
    winter = json.loads((out / "winds_northern_winter.geojson").read_text())
    print()
    print("{:<12} {:>6} {:>6} {:>7} {:>6} {:>6} {:>10} {:>10}".format(
        "place", "model", "Beck", "mm", "mean", "range", "Jul wind", "Jan wind"))
    for name, (place_lat, place_lon) in PLACES.items():
        got = at(model, place_lat, place_lon, resolution)
        want = at(reference, place_lat, place_lon, resolution)
        print("{:<12} {:>6} {:>6} {:>7.0f} {:>6.1f} {:>6.1f} {:>10} {:>10}".format(
            name,
            NAMES.get(got, "-") if got == got else "sea",
            NAMES.get(want, "-") if want == want else "sea",
            at(rain, place_lat, place_lon, resolution),
            at(mean, place_lat, place_lon, resolution),
            at(warm, place_lat, place_lon, resolution) - at(cold, place_lat, place_lon, resolution),
            bearing(summer, place_lat, place_lon),
            bearing(winter, place_lat, place_lon),
        ))


if __name__ == "__main__":
    if not BECK.is_file():
        raise SystemExit("{} is missing; run scripts/fetch_koppen.sh".format(BECK))
    main(Path(sys.argv[1]))
