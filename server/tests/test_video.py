import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

import shamash_server as srv


def webm() -> bytes:
    with tempfile.TemporaryDirectory() as scratch:
        target = Path(scratch) / "clip.webm"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=red:s=64x48:d=0.5:r=10",
                "-c:v",
                "libvpx-vp9",
                str(target),
            ],
            check=True,
        )
        return target.read_bytes()


class Video(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(srv.create_app())

    def test_without_ffmpeg_mp4_is_not_offered_and_refused(self):
        with mock.patch.object(srv.video, "converter", return_value=None):
            self.assertEqual(self.client.get("/v1/video").json(), {"mp4": False})
            answer = self.client.post("/v1/video:mp4", content=b"webm")
        self.assertEqual(answer.status_code, 503)
        self.assertEqual(answer.json()["error"]["code"], "VIDEO_CONVERTER_MISSING")

    def test_something_that_is_not_a_video_is_rejected(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("no ffmpeg")
        answer = self.client.post("/v1/video:mp4", content=b"not a video")
        self.assertEqual(answer.status_code, 422)
        self.assertEqual(answer.json()["error"]["code"], "VIDEO_REJECTED")

    @unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
    def test_a_webm_comes_back_as_an_mp4(self):
        self.assertEqual(self.client.get("/v1/video").json(), {"mp4": True})
        answer = self.client.post("/v1/video:mp4", content=webm())
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer.headers["content-type"], "video/mp4")
        self.assertEqual(answer.content[4:8], b"ftyp")
