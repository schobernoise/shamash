from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy

import shamash as sh

# Adobe Photoshop File Formats Specification,
# https://www.adobe.com/devnet-apps/photoshop/fileformatashtml/ ; PackBits per
# Apple Technical Note TN1023. Only the subset shamash needs: 8-bit RGB, normal layers.

SIGNATURE = b"8BPS"
RGB = 3
RAW, RLE, ZIP, ZIP_PREDICTED = 0, 1, 2, 3
HIDDEN = 0x02
ALPHA = -1
NORMAL_BLEND = (b"norm", b"mron")
COLOURS = (0, 1, 2)


@dataclass
class Layer:
    name: str
    top: int = 0
    left: int = 0
    bottom: int = 0
    right: int = 0
    visible: bool = True
    opacity: int = 255
    blend: bytes = b"norm"
    channels: list = field(default_factory=list)
    record: bytes | None = None
    data: list = field(default_factory=list)

    @property
    def size(self) -> tuple:
        return self.bottom - self.top, self.right - self.left

    def pixels(self) -> numpy.ndarray:
        height, width = self.size
        rgba = numpy.zeros((height, width, 4), numpy.uint8)
        rgba[..., 3] = 255
        for channel_id, chunk in zip(self.channels, self.data):
            if channel_id in COLOURS or channel_id == ALPHA:
                rgba[..., 3 if channel_id == ALPHA else channel_id] = decoded(
                    chunk, height, width, self.name
                )
        return rgba

    def put(self, rgba: numpy.ndarray, top: int = 0, left: int = 0) -> None:
        height, width = rgba.shape[:2]
        self.top, self.left, self.bottom, self.right = (
            top,
            left,
            top + height,
            left + width,
        )
        self.channels = [ALPHA, 0, 1, 2]
        self.data = [
            (
                struct.pack(">H", ZIP)
                + zlib.compress(numpy.ascontiguousarray(rgba[..., index]).tobytes(), 6)
                if rgba.size
                else struct.pack(">H", RAW)
            )
            for index in (3, 0, 1, 2)
        ]
        self.record = None


@dataclass
class Document:
    width: int
    height: int
    layers: list = field(default_factory=list)
    colour_mode: bytes = b""
    resources: bytes = b""
    tail: bytes = b""

    def layer(self, name: str) -> Layer | None:
        return next((layer for layer in self.layers if layer.name == name), None)


def unpacked(data: bytes, size: int, what: str) -> bytes:
    out, i, end = bytearray(), 0, len(data)
    while i < end:
        n = data[i]
        i += 1
        if n < 128:
            out += data[i : i + n + 1]
            i += n + 1
        elif n > 128:
            out += data[i : i + 1] * (257 - n)
            i += 1
    if len(out) != size:
        raise ValueError(
            "{}: PackBits gave {} bytes, expected {}".format(what, len(out), size)
        )
    return bytes(out)


def decoded(chunk: bytes, height: int, width: int, what: str) -> numpy.ndarray:
    compression, body = struct.unpack(">H", chunk[:2])[0], chunk[2:]
    size = height * width
    if compression == RAW:
        raw = body[:size]
    elif compression == RLE:
        raw = unpacked(body[2 * height :], size, what)
    elif compression == ZIP:
        raw = zlib.decompress(body)
    else:
        raise ValueError(
            "{}: compression {} (ZIP with prediction) is not read".format(
                what, compression
            )
        )
    return numpy.frombuffer(raw, numpy.uint8, size).reshape(height, width)


def blank_rows(width: int) -> bytes:
    full, rest = divmod(width, 128)
    row = b"\x81\x00" * full
    if rest == 1:
        row += b"\x00\x00"
    elif rest:
        row += bytes([257 - rest, 0])
    return row


def pascal(name: str) -> bytes:
    text = name.encode("ascii", "replace")[:255]
    data = bytes([len(text)]) + text
    return data + b"\x00" * (-len(data) % 4)


def unicode_name(name: str) -> bytes:
    text = struct.pack(">I", len(name)) + name.encode("utf-16-be")
    text += b"\x00" * (len(text) % 2)
    return b"8BIMluni" + struct.pack(">I", len(text)) + text


def record_of(layer: Layer) -> bytes:
    channels = b"".join(
        struct.pack(">hI", channel_id, len(chunk))
        for channel_id, chunk in zip(layer.channels, layer.data)
    )
    extra = struct.pack(">II", 0, 0) + pascal(layer.name) + unicode_name(layer.name)
    return (
        struct.pack(
            ">iiiiH",
            layer.top,
            layer.left,
            layer.bottom,
            layer.right,
            len(layer.channels),
        )
        + channels
        + b"8BIM"
        + layer.blend
        + struct.pack(">BBBB", layer.opacity, 0, 0 if layer.visible else HIDDEN, 0)
        + struct.pack(">I", len(extra))
        + extra
    )


def visibility_patched(layer: Layer) -> bytes:
    record = bytearray(layer.record)
    opacity = 18 + 6 * len(layer.channels) + 8
    record[opacity] = layer.opacity
    record[opacity + 2] = (record[opacity + 2] & ~HIDDEN) | (
        0 if layer.visible else HIDDEN
    )
    return bytes(record)


def dumps(document: Document) -> bytes:
    records = b"".join(
        record_of(l) if l.record is None else visibility_patched(l)
        for l in document.layers
    )
    data = b"".join(chunk for layer in document.layers for chunk in layer.data)
    info = struct.pack(">h", len(document.layers)) + records + data
    info += b"\x00" * (len(info) % 2)
    layers = (
        struct.pack(">I", len(info)) + info + (document.tail or struct.pack(">I", 0))
    )
    row = blank_rows(document.width)
    merged = (
        struct.pack(">H", RLE)
        + struct.pack(">H", len(row)) * (3 * document.height)
        + row * (3 * document.height)
    )
    return (
        SIGNATURE
        + struct.pack(">H6xHIIHH", 1, 3, document.height, document.width, 8, RGB)
        + struct.pack(">I", len(document.colour_mode))
        + document.colour_mode
        + struct.pack(">I", len(document.resources))
        + document.resources
        + struct.pack(">I", len(layers))
        + layers
        + merged
    )


def write(path: Path, document: Document) -> bool:
    data = dumps(document)
    if (
        path.is_file()
        and path.stat().st_size == len(data)
        and path.read_bytes() == data
    ):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(data)
    sh.utils.replace_file(temporary, path)
    return True


class Reader:
    def __init__(self, data: bytes, what: str):
        self.data, self.at, self.what = data, 0, what

    def take(self, size: int) -> bytes:
        chunk = self.data[self.at : self.at + size]
        if len(chunk) != size:
            raise ValueError("{}: ends early, at byte {}".format(self.what, self.at))
        self.at += size
        return chunk

    def unpack(self, form: str):
        return struct.unpack(form, self.take(struct.calcsize(form)))

    def block(self) -> bytes:
        return self.take(self.unpack(">I")[0])


def read(path: Path) -> Document:
    what = str(path)
    reader = Reader(Path(path).read_bytes(), what)
    signature, version, channels, height, width, depth, mode = reader.unpack(
        ">4sH6xHIIHH"
    )
    if signature != SIGNATURE or version != 1:
        raise sh.core.exceptions.MapProjectError(
            what, "not a PSD (a PSB or another file)"
        )
    if depth != 8 or mode != RGB:
        raise sh.core.exceptions.MapProjectError(
            what,
            "is {}-bit in colour mode {}; shamash reads 8-bit RGB only".format(
                depth, mode
            ),
        )
    document = Document(
        width, height, colour_mode=reader.block(), resources=reader.block()
    )
    section = Reader(reader.block(), what)
    info = Reader(section.block(), what) if section.data else Reader(b"", what)
    document.tail = section.data[section.at :]
    if not info.data:
        return document
    count, lengths = abs(info.unpack(">h")[0]), []
    for _ in range(count):
        start = info.at
        top, left, bottom, right, number = info.unpack(">iiiiH")
        listed = [info.unpack(">hI") for _ in range(number)]
        _, blend, opacity, _, flags, _ = info.unpack(">4s4sBBBB")
        extra = Reader(info.block(), what)
        mask, ranges = extra.block(), extra.block()
        length = extra.unpack(">B")[0]
        name = extra.take(length).decode("latin-1")
        extra.at += -(1 + length) % 4
        while extra.at + 12 <= len(extra.data):
            _, key = extra.unpack(">4s4s")
            body = extra.block()
            if key == b"luni":
                name = body[4 : 4 + 2 * struct.unpack(">I", body[:4])[0]].decode(
                    "utf-16-be"
                )
        layer = Layer(
            name,
            top,
            left,
            bottom,
            right,
            not flags & HIDDEN,
            opacity,
            blend,
            [channel_id for channel_id, _ in listed],
            info.data[start : info.at],
        )
        if (
            mask
            or any(channel_id < ALPHA for channel_id in layer.channels)
            or blend not in NORMAL_BLEND
        ):
            sh.logger.warning(
                "%s: layer %r has a mask or blend mode %s, which shamash ignores",
                what,
                name,
                blend.decode(),
            )
        document.layers.append(layer)
        lengths.append([size for _, size in listed])
    for layer, sizes in zip(document.layers, lengths):
        layer.data = [info.take(size) for size in sizes]
    return document


def composite(layers: list, width: int, height: int, base=None) -> numpy.ndarray:
    canvas = numpy.zeros((height, width, 4), numpy.uint8) if base is None else base
    for layer in layers:
        rows, cols = layer.size
        if not rows or not cols:
            continue
        top, left = max(layer.top, 0), max(layer.left, 0)
        bottom, right = min(layer.bottom, height), min(layer.right, width)
        if bottom <= top or right <= left:
            continue
        pixels = layer.pixels()[
            top - layer.top : bottom - layer.top, left - layer.left : right - layer.left
        ]
        for start in range(0, bottom - top, 512):
            end = min(start + 512, bottom - top)
            src = pixels[start:end].astype(numpy.float32) / 255
            dst = (
                canvas[top + start : top + end, left:right].astype(numpy.float32) / 255
            )
            a = src[..., 3:] * (layer.opacity / 255)
            out_a = a + dst[..., 3:] * (1 - a)
            colour = src[..., :3] * a + dst[..., :3] * dst[..., 3:] * (1 - a)
            colour = numpy.divide(
                colour, out_a, out=numpy.zeros_like(colour), where=out_a > 0
            )
            done = numpy.concatenate([colour, out_a], axis=-1)
            canvas[top + start : top + end, left:right] = numpy.rint(done * 255).astype(
                numpy.uint8
            )
    return canvas
