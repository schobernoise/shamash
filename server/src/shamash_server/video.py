from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import shamash_server as srv

TIMEOUT_SECONDS = 300


def converter() -> str | None:
    return shutil.which("ffmpeg")


def to_mp4(webm: bytes) -> bytes:
    program = converter()
    if program is None:
        raise srv.errors.VideoConverterMissingError()
    with tempfile.TemporaryDirectory() as scratch:
        source, target = Path(scratch) / "in.webm", Path(scratch) / "out.mp4"
        source.write_bytes(webm)
        done = subprocess.run(
            [
                program,
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(source),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-vf",
                "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                "-movflags",
                "+faststart",
                "-an",
                str(target),
            ],
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
        if done.returncode != 0 or not target.is_file():
            raise srv.errors.VideoRejectedError(
                done.stderr.strip().splitlines()[-1]
                if done.stderr.strip()
                else "exit code {}".format(done.returncode)
            )
        return target.read_bytes()
