import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

STARTUP_SECONDS = 120


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def open_page(debugging: int) -> str | None:
    try:
        with urllib.request.urlopen("http://127.0.0.1:{}/json/list".format(debugging), timeout=2) as answer:
            pages = json.load(answer)
    except OSError:
        return None
    return next((p["url"] for p in pages if p["type"] == "page" and p["title"] and p["url"].startswith("http://127.0.0.1:")), None)


def check(executable: Path, data: str) -> None:
    debugging = free_port()
    started = time.monotonic()
    app = subprocess.Popen([str(executable), "--user-data-dir=" + data, "--remote-debugging-port={}".format(debugging)])
    try:
        while time.monotonic() - started < STARTUP_SECONDS:
            if app.poll() is not None:
                sys.exit("the app exited with {}".format(app.returncode))
            page = open_page(debugging)
            if page:
                print("the app opened {} after {:.1f} s".format(page, time.monotonic() - started))
                return
            time.sleep(0.5)
        logs = "\n".join(p.read_text("utf-8", "replace") for p in Path(data).rglob("server.log"))
        sys.exit("the app opened no page within {} s\n{}".format(STARTUP_SECONDS, logs))
    finally:
        subprocess.run(["taskkill", "/PID", str(app.pid), "/T", "/F"], capture_output=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        check(Path(sys.argv[1]).resolve(), directory)
