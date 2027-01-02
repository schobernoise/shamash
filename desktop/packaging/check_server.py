import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

EXE = ".exe" if sys.platform == "win32" else ""
STARTUP_SECONDS = 120
LENSES = {"seasons": "Planet", "climate": "Planet", "tides": "Planet", "calendar": "Planet", "life": "Biosphere", "plant-colour": "Biosphere"}
PREVIEWS = ("texture", "deserts", "networks")


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def request(url: str, body: bytes | None = None) -> bytes:
    asked = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(asked, timeout=120) as answer:
            return answer.read()
    except urllib.error.HTTPError as error:
        sys.exit("{} answered {}: {}".format(url, error.code, error.read().decode("utf-8", "replace")))


def wait_until_healthy(server, url: str, log: Path) -> None:
    deadline = time.monotonic() + STARTUP_SECONDS
    while time.monotonic() < deadline:
        if server.poll() is not None:
            sys.exit("the bundled server exited with {}:\n{}".format(server.returncode, log.read_text("utf-8", "replace")))
        try:
            urllib.request.urlopen(url + "/healthz", timeout=2).close()
            return
        except OSError:
            time.sleep(0.2)
    sys.exit("the bundled server did not answer within {} s:\n{}".format(STARTUP_SECONDS, log.read_text("utf-8", "replace")))


def check_server(folder: Path, work: Path) -> None:
    port = free_port()
    url = "http://127.0.0.1:{}".format(port)
    log = work / "server.log"
    with log.open("wb") as output:
        started = time.monotonic()
        server = subprocess.Popen(
            [str(folder / ("shamash-server" + EXE)), "--host", "127.0.0.1", "--port", str(port)],
            cwd=work,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
        try:
            wait_until_healthy(server, url, log)
            print("server answers after {:.1f} s".format(time.monotonic() - started))
            offered = json.loads(request(url + "/openapi.json"))["paths"]["/v1/world:lens"]["post"]["parameters"]
            names = next(p for p in offered if p["name"] == "lens")["schema"]["enum"]
            if set(names) != set(LENSES):
                sys.exit("the server's lenses are {}, this check knows {}".format(sorted(names), sorted(LENSES)))
            world = request(url + "/v1/world/default")
            entities = json.loads(world)["world"]["entities"]
            for lens, wanted in LENSES.items():
                entity = next(e["id"] for e in entities if e["type"] == wanted)
                request("{}/v1/world:lens?entity_id={}&lens={}".format(url, entity, lens), world)
                print("lens {} of {} computed".format(lens, entity))
        finally:
            server.kill()
            server.wait()


def run(command: list, cwd: Path) -> None:
    done = subprocess.run([str(part) for part in command], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        sys.exit("{} failed with {}:\n{}{}".format(" ".join(map(str, command)), done.returncode, done.stdout, done.stderr))


def check_cli(folder: Path, work: Path) -> None:
    cli = folder / ("shamash" + EXE)
    project = work / "project"
    run([cli, "map", "init", "earth", project, "--preset", "ocean", "--width", "1024", "--moon-width", "512"], work)
    for step in PREVIEWS:
        run([cli, "map", "preview", project, step], work)
        print("map preview {} ran".format(step))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        check_server(Path(sys.argv[1]).resolve(), Path(directory))
        check_cli(Path(sys.argv[1]).resolve(), Path(directory))
