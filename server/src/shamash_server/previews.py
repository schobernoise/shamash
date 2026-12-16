from __future__ import annotations

import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List

import shamash as sh
import shamash_server as srv

RUNNING, DONE, FAILED, REPLACED = "running", "done", "failed", "replaced"


@dataclass
class Preview:
    body: str
    step: str
    process: subprocess.Popen
    at: int | None = None
    started: float = field(default_factory=time.time)
    state: str = RUNNING
    error: str | None = None
    replaced: bool = False

    def describe(self) -> Dict[str, Any]:
        return {
            "body": self.body,
            "step": self.step,
            "at": self.at,
            "state": self.state,
            "error": self.error,
            "started": self.started,
        }


_previews: Dict[str, Preview] = {}
_starting = threading.Lock()


def start(body_id: str, step: str, at: int | None = None) -> Preview:
    if step not in sh.services.previews.STEPS:
        raise srv.errors.UnknownPreviewError(step, sh.services.previews.STEPS)
    directory = srv.projects.open_project()
    command = [
        srv.jobs.cli(),
        "map",
        "preview",
        str(directory),
        step,
        "--body",
        body_id,
    ] + ([] if at is None else ["--at", str(at)])
    with _starting:
        active = srv.jobs.running()
        if active:
            raise srv.errors.JobRunningError(active.id)
        previous = _previews.get(body_id)
        if previous and previous.state == RUNNING:
            previous.replaced = True
            srv.jobs.kill_group(previous.process)
        preview = Preview(body_id, step, _spawn(command), at)
        _previews[body_id] = preview
    threading.Thread(target=_read, args=(preview,), daemon=True).start()
    return preview


def _read(preview: Preview) -> None:
    for line in preview.process.stdout:
        record = sh.utils.parse_record(line.rstrip())
        if record and record[0] == "ERROR" and record[1] != "EXIT FAILED":
            preview.error = record[1]
    code = preview.process.wait()
    preview.state = REPLACED if preview.replaced else DONE if code == 0 else FAILED
    sh.logger.info("Preview of %s for %s %s", preview.step, preview.body, preview.state)


def describe() -> List[Dict[str, Any]]:
    return [preview.describe() for preview in _previews.values()]


@dataclass
class Render(Preview):
    start: int = 0
    end: int = 0
    frames: int = 1
    done: int = 0
    total: int | None = None

    def describe(self) -> Dict[str, Any]:
        return {
            **super().describe(),
            "start": self.start,
            "end": self.end,
            "frames": self.frames,
            "done": self.done,
            "total": self.total,
        }


_render: Render | None = None


def start_render(body_id: str, step: str, start: int, end: int, frames: int) -> Render:
    global _render
    if step not in sh.services.previews.STEPS:
        raise srv.errors.UnknownPreviewError(step, sh.services.previews.STEPS)
    directory = srv.projects.open_project()
    command = [
        srv.jobs.cli(), "map", "render", str(directory), step, "--body", body_id,
        "--from", str(start), "--to", str(end), "--frames", str(frames),
    ]
    with _starting:
        active = srv.jobs.running()
        if active:
            raise srv.errors.JobRunningError(active.id)
        stop_render()
        process = _spawn(command)
        _render = Render(body_id, step, process, start=start, end=end, frames=frames)
    threading.Thread(target=_read_render, args=(_render,), daemon=True).start()
    return _render


def _spawn(command: list) -> subprocess.Popen:
    return subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={
            **sh.services.build.host_environment(),
            "PYTHONUNBUFFERED": "1",
            "PYTHONIOENCODING": "utf-8",
        },
        **srv.jobs.OWN_PROCESS_GROUP,
    )


def _read_render(render: Render) -> None:
    for line in render.process.stdout:
        record = sh.utils.parse_record(line.rstrip())
        if not record:
            continue
        part = srv.jobs.PART.match(record[1])
        if part:
            render.done, render.total = int(part[1]), int(part[2])
        elif record[0] == "ERROR" and record[1] != "EXIT FAILED":
            render.error = record[1]
    code = render.process.wait()
    render.state = REPLACED if render.replaced else DONE if code == 0 else FAILED
    sh.logger.info("Render of %s for %s %s", render.step, render.body, render.state)


def describe_render() -> Dict[str, Any] | None:
    return _render.describe() if _render else None


def stop_render() -> Dict[str, Any] | None:
    if _render and _render.state == RUNNING:
        _render.replaced = True
        srv.jobs.kill_group(_render.process)
        _render.process.wait()
    return describe_render()


def stop_all() -> None:
    stop_render()
    for preview in _previews.values():
        if preview.state == RUNNING:
            preview.replaced = True
            srv.jobs.kill_group(preview.process)
            preview.process.wait()


def rendered(body_id: str, step: str) -> List[int]:
    if step not in sh.services.previews.STEPS:
        raise srv.errors.UnknownPreviewError(step, sh.services.previews.STEPS)
    directory = srv.projects.open_project()
    with srv.projects._project_world(directory):
        return sh.services.previews.rendered(directory, body_id, step)


def cache_size() -> int:
    return sh.services.previews.cache_size(srv.projects.open_project())


def clear_cache() -> int:
    directory = srv.projects.open_project()
    with _starting:
        active = srv.jobs.running()
        if active:
            raise srv.errors.JobRunningError(active.id)
        stop_all()
        return sh.services.previews.clear_cache(directory)
