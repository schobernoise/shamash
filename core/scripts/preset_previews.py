import argparse
import json
from pathlib import Path

import numpy
import orogen.grid
from PIL import Image

SIZE = 192
CENTRE_LAT = 15.0
LIGHT = numpy.array([-0.45, 0.5, 0.74])


def latest(project: Path, body: str, step: str, name: str) -> Path:
    found = sorted((project / body / step).glob("*/" + name))
    if not found:
        raise SystemExit("{}: no {} under {}/{}".format(project, name, body, step))
    return found[-1]


def landward_longitude(dem: Path) -> float:
    heights = orogen.grid.read_png16(
        dem, *json.loads(dem.with_name("dem.json").read_text())["elevation"]
    )
    rows, columns = heights.shape
    latitudes = numpy.radians(90 - (numpy.arange(rows) + 0.5) * 180 / rows)
    land = ((heights > 0) * numpy.cos(latitudes)[:, None]).sum(axis=0)
    seen = numpy.convolve(
        numpy.concatenate([land, land]), numpy.ones(columns // 2), "valid"
    )[:columns]
    return (numpy.argmax(seen) + columns // 4 + 0.5) * 360 / columns - 180


def globe(texture: numpy.ndarray, centre_lon: float) -> Image.Image:
    height, width = texture.shape[:2]
    axis = (numpy.arange(SIZE) + 0.5) / SIZE * 2 - 1
    x, y = numpy.meshgrid(axis, -axis)
    inside = x**2 + y**2 <= 1
    z = numpy.sqrt(numpy.clip(1 - x**2 - y**2, 0, 1))
    lat0, lon0 = numpy.radians(CENTRE_LAT), numpy.radians(centre_lon)
    lat = numpy.arcsin(numpy.clip(y * numpy.cos(lat0) + z * numpy.sin(lat0), -1, 1))
    lon = lon0 + numpy.arctan2(x, z * numpy.cos(lat0) - y * numpy.sin(lat0))
    column = ((lon / (2 * numpy.pi) + 0.5) % 1 * width).astype(int) % width
    row = numpy.clip(((0.5 - lat / numpy.pi) * height).astype(int), 0, height - 1)
    light = numpy.clip(
        numpy.stack([x, y, z], axis=-1) @ (LIGHT / numpy.linalg.norm(LIGHT)), 0, 1
    )
    rgb = texture[row, column, :3] * (0.25 + 0.75 * light[..., None])
    alpha = numpy.where(inside, 255, 0)
    return Image.fromarray(numpy.dstack([rgb, alpha]).astype(numpy.uint8), "RGBA")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render each preset project's latest built texture as a small "
        "globe, OUT/<project name>.webp, for the desktop's welcome cards."
    )
    parser.add_argument("out", type=Path)
    parser.add_argument("projects", type=Path, nargs="+")
    parser.add_argument("--body", default="earth")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for project in args.projects:
        texture = numpy.asarray(
            Image.open(latest(project, args.body, "texture", "texture.png")).convert(
                "RGB"
            )
        )
        centre_lon = landward_longitude(
            latest(project, args.body, "terrain", "dem.png")
        )
        target = args.out / "{}.webp".format(project.name)
        globe(texture.astype(float), centre_lon).save(
            target, lossless=False, quality=85
        )
        print("wrote", target, "facing {:.0f} deg".format(centre_lon))


if __name__ == "__main__":
    main()
