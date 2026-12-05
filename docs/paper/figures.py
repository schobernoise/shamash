import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import BoundaryNorm, ListedColormap, TwoSlopeNorm
from matplotlib.lines import Line2D
from PIL import Image
from shapely.geometry import shape

EXTENT = (-180, 180, -90, 90)
FULL_WIDTH = 7.1
BOUNDARY_COLOURS = {
    "collision": "#D55E00",
    "ridge": "#0072B2",
    "arc": "#E69F00",
    "transform": "#7A5195",
    "rift": "#009E73",
    "subduction": "#CC79A7",
}
LAND, SEA, INK = "#d9cfb8", "#eef3f7", "#222222"

plt.rcParams.update({
    "font.size": 7,
    "font.family": "serif",
    "axes.linewidth": 0.4,
    "xtick.major.width": 0.4,
    "ytick.major.width": 0.4,
    "savefig.dpi": 300,
})


def features(path: Path) -> list:
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def read_asc(path: Path) -> numpy.ndarray:
    header = dict(line.split() for line in path.read_text().splitlines()[:6])
    values = numpy.loadtxt(path, skiprows=6)
    return numpy.where(values == float(header["NODATA_value"]), numpy.nan, values)


def read_dem(directory: Path) -> numpy.ndarray:
    low, high = json.loads((directory / "dem.json").read_text())["elevation"]
    grey = numpy.asarray(Image.open(directory / "dem.png"), dtype=float)
    return low + grey / 65535 * (high - low)


def rings(feature) -> list:
    geometry = shape(feature["geometry"])
    return [numpy.asarray(part.exterior.coords) for part in getattr(geometry, "geoms", [geometry])]


def lines(feature) -> list:
    geometry = shape(feature["geometry"])
    return [numpy.asarray(part.coords) for part in getattr(geometry, "geoms", [geometry])]


def fill(ax, found, **style) -> None:
    ax.add_collection(PolyCollection([ring for f in found for ring in rings(f)], **style))


def frame(ax, title: str) -> None:
    ax.set_xlim(-180, 180)
    ax.set_ylim(-90, 90)
    ax.set_aspect("equal")
    ax.set_xticks(range(-180, 181, 60))
    ax.set_yticks(range(-90, 91, 30))
    ax.tick_params(length=2, labelsize=5)
    ax.set_title(title, fontsize=7, loc="left")


def raster(ax, values, title, label, **style) -> None:
    image = ax.imshow(values, extent=EXTENT, interpolation="nearest", **style)
    frame(ax, title)
    bar = ax.figure.colorbar(image, ax=ax, orientation="horizontal", pad=0.09, fraction=0.05, aspect=40)
    bar.set_label(label, fontsize=6)
    bar.ax.tick_params(length=2, labelsize=5)
    bar.outline.set_linewidth(0.4)


def save(figure, out: Path, name: str) -> None:
    figure.savefig(out / name, bbox_inches="tight")
    plt.close(figure)
    print("wrote", out / name)


def first_snapshot(body: Path) -> Path:
    found = [p for p in (body / "tectonics").glob(body.name + "-*") if p.name.rsplit("-", 1)[1].isdigit()]
    if not found:
        raise SystemExit("no snapshot in {}".format(body / "tectonics"))
    return min(found, key=lambda p: int(p.name.rsplit("-", 1)[1]))


def plates(body: Path, out: Path) -> None:
    phase = first_snapshot(body)
    figure, axes = plt.subplots(1, 2, figsize=(FULL_WIDTH, 2.2))
    states = (
        ("(a) erzeugt, 200 Ma", phase / "seed" / "plates.geojson", phase / "seed" / "continents.geojson"),
        ("(b) rekonstruiert, 0 Ma", phase / "reconstructed" / "plates_0Ma.geojson", phase / "reconstructed" / "continents_0Ma.geojson"),
    )
    for ax, (title, plate_path, land_path) in zip(axes, states):
        ax.set_facecolor(SEA)
        fill(ax, features(land_path), facecolor=LAND, edgecolor="none")
        fill(ax, features(plate_path), facecolor="none", edgecolor=INK, linewidth=0.4)
        frame(ax, title)
    for feature in features(phase / "seed" / "plates.geojson"):
        motion = feature["properties"]
        if not motion.get("speed"):
            continue
        at = shape(feature["geometry"]).representative_point()
        turn = numpy.radians(motion["direction"])
        reach = motion["speed"] / 10
        axes[0].annotate(
            "",
            (at.x + reach * numpy.sin(turn), at.y + reach * numpy.cos(turn)),
            (at.x, at.y),
            arrowprops={"arrowstyle": "-|>", "color": "#0072B2", "linewidth": 0.6, "mutation_scale": 5},
        )
    save(figure, out, "plates.pdf")


def boundaries(body: Path, out: Path) -> None:
    phase = first_snapshot(body)
    figure, ax = plt.subplots(figsize=(FULL_WIDTH, 3.4))
    ax.set_facecolor(SEA)
    fill(ax, features(phase / "reconstructed" / "continents_0Ma.geojson"), facecolor=LAND, edgecolor="none")
    samples = features(body / "orogen" / "boundaries.geojson")
    for kind, colour in BOUNDARY_COLOURS.items():
        points = numpy.array([s["geometry"]["coordinates"] for s in samples if s["properties"]["kind"] == kind])
        if points.size:
            ax.scatter(points[:, 0], points[:, 1], s=1.2, color=colour, linewidths=0)
    frame(ax, "Plattengrenzen bei 0 Ma nach Typ")
    ax.legend(
        handles=[Line2D([], [], marker="o", linestyle="", markersize=3, color=c, label=k) for k, c in BOUNDARY_COLOURS.items()],
        loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=6, frameon=False, fontsize=6,
    )
    save(figure, out, "boundaries.pdf")


def terrain(body: Path, out: Path) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(FULL_WIDTH, 2.6))
    raster(axes[0], read_asc(body / "orogen" / "seafloor_age.asc"), "(a) Alter des Meeresbodens", "Myr", cmap="Blues")
    raster(
        axes[1], read_dem(body / "terrain"), "(b) DEM vor der Erosion", "m",
        cmap="BrBG_r", norm=TwoSlopeNorm(0, -8500, 8500),
    )
    for ax in axes:
        ax.set_facecolor(LAND)
    save(figure, out, "terrain.pdf")


def climate(body: Path, out: Path) -> None:
    found = body / "climate"
    figure, axes = plt.subplots(2, 2, figsize=(FULL_WIDTH, 5.0))
    raster(
        axes[0, 0], read_asc(found / "temperature_mean_c.asc"), "(a) Jahresmitteltemperatur", "°C",
        cmap="RdBu_r", norm=TwoSlopeNorm(0, -50, 35),
    )
    raster(axes[0, 1], read_asc(found / "precipitation_mm.asc"), "(b) Jahresniederschlag", "mm", cmap="Blues", vmin=0, vmax=3000)
    raster(axes[1, 0], read_asc(found / "sea_ice_months.asc"), "(c) Monate mit Meereis", "Monate", cmap="Purples", vmin=0, vmax=12)
    axes[1, 0].set_facecolor(LAND)
    legend = json.loads((found / "koppen.json").read_text())
    classes = read_asc(found / "koppen.asc")
    colours = ListedColormap([numpy.array(entry["rgb"]) / 255 for entry in legend])
    codes = [entry["code"] for entry in legend]
    axes[1, 1].set_facecolor(SEA)
    axes[1, 1].imshow(classes, extent=EXTENT, interpolation="nearest", cmap=colours, norm=BoundaryNorm([c - 0.5 for c in codes] + [codes[-1] + 0.5], len(codes)))
    frame(axes[1, 1], "(d) Köppen-Geiger-Klassen")
    present = [entry for entry in legend if (classes == entry["code"]).any()]
    axes[1, 1].legend(
        handles=[Line2D([], [], marker="s", linestyle="", markersize=4, color=numpy.array(e["rgb"]) / 255, label=e["name"]) for e in present],
        loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=9, frameon=False, fontsize=5, columnspacing=0.6, handletextpad=0.1,
    )
    winds = features(found / "winds_northern_summer.geojson")
    axes[0, 0].add_collection(LineCollection([lines(w)[0] for w in winds[::3]], colors=INK, linewidths=0.25, alpha=0.5))
    save(figure, out, "climate.pdf")


def water(body: Path, out: Path) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(FULL_WIDTH, 2.6))
    heights = read_dem(body / "erosion")
    change = heights - read_dem(body / "terrain")
    raster(axes[0], numpy.where(heights > 0, change, numpy.nan), "(a) Höhenänderung durch 5 Myr Erosion", "m", cmap="PuOr", norm=TwoSlopeNorm(0, -3000, 3000))
    axes[0].set_facecolor(SEA)
    ax = axes[1]
    ax.set_facecolor(SEA)
    ax.imshow(numpy.where(heights > 0, heights, numpy.nan), extent=EXTENT, cmap="Greys", vmin=-1500, vmax=9000, interpolation="nearest")
    fill(ax, features(body / "deserts" / "ergs.geojson"), facecolor="#E69F00", edgecolor="none", alpha=0.7)
    rivers = [f for f in features(body / "hydrology" / "rivers.geojson") if f["properties"]["order"] >= 3]
    for feature in rivers:
        ax.add_collection(LineCollection(lines(feature), colors="#0072B2", linewidths=0.15 * feature["properties"]["order"]))
    fill(ax, [f for f in features(body / "hydrology" / "lakes.geojson") if f["properties"]["kind"] != "salt flat"], facecolor="#0072B2", edgecolor="none")
    frame(ax, "(b) Flüsse (Strahler ≥ 3), Seen, Sandmeere")
    ax.legend(
        handles=[
            Line2D([], [], color="#0072B2", linewidth=0.8, label="Flüsse, Seen"),
            Line2D([], [], marker="s", linestyle="", markersize=4, color="#E69F00", label="Sandmeere"),
        ],
        loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, frameon=False, fontsize=6,
    )
    save(figure, out, "water.pdf")


if __name__ == "__main__":
    body, out = Path(sys.argv[1]), Path(__file__).parent / "figures"
    out.mkdir(exist_ok=True)
    for draw in (plates, boundaries, terrain, climate, water):
        draw(body, out)
