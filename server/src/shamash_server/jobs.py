from __future__ import annotations

import asyncio
import itertools
import os
import re
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator, Dict, Iterator, List

import shamash as sh
import shamash_server as srv

RUNNING, SUCCEEDED, FAILED, CANCELLED = "running", "succeeded", "failed", "cancelled"
STEP = re.compile(r"^\[(\d+)/(\d+)\] (.*)$")
PART = re.compile(r"^\((\d+)/(\d+)\) (.*)$")
LOUD = ("WARNING", "ERROR", "CRITICAL")
POLL_SECONDS = 0.1
WINDOWS = sys.platform == "win32"
OWN_PROCESS_GROUP: Dict[str, Any] = (
    {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
    if WINDOWS
    else {"start_new_session": True}
)


@dataclass
class Job:
    id: int
    steps: List[str] | None
    process: subprocess.Popen
    started: float = field(default_factory=time.time)
    ended: float | None = None
    state: str = RUNNING
    exit_code: int | None = None
    cancelled: bool = False
    verbose: bool = False
    events: List[Dict[str, Any]] = field(default_factory=list)

    def describe(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "steps": self.steps,
            "state": self.state,
            "exit_code": self.exit_code,
            "started": self.started,
            "ended": self.ended,
            "events": len(self.events),
        }


_jobs: Dict[int, Job] = {}
_ids = itertools.count(1)
_starting = threading.Lock()


EXPORTS = "exports"


def build_steps() -> List[Dict[str, str]]:
    return [
        {"name": name, "label": label}
        for name, label, _ in sh.services.BuildService().steps()
    ]


def cli() -> str:
    sibling = Path(sys.executable).with_name("shamash.exe" if WINDOWS else "shamash")
    program = srv.settings.executable or str(sibling)
    if not Path(program).is_file():
        raise srv.errors.JobProgramMissingError(program)
    return program


def _checked(steps: List[str] | None) -> List[str] | None:
    if steps is None:
        return None
    known = [step["name"] for step in build_steps()]
    unknown = sorted(set(steps) - set(known))
    if unknown or not steps:
        raise srv.errors.UnknownBuildStepError(unknown, known)
    return steps


def _build(directory: Path, steps: List[str] | None) -> List[str]:
    return [cli(), "map", "build", str(directory)] + (
        ["--steps", *steps] if steps else []
    )


def running() -> Job | None:
    return next((job for job in _jobs.values() if job.state == RUNNING), None)


def start(
    steps: List[str] | None,
    snapshot: str | None = None,
    plates: bool = False,
    next_snapshot: bool = False,
    export: str | None = None,
    body: str | None = None,
    verbose: bool = False,
    repaint_texture: bool = False,
    template: str | None = None,
    snapshot_at: int | None = None,
    remove_snapshot: str | None = None,
    extend: int | None = None,
    remove_snapshots: bool = False,
) -> Job:
    directory = srv.projects.open_project()
    if template:
        srv.templates.known(template)
        if directory.exists() and any(directory.iterdir()):
            raise srv.errors.ProjectNotEmptyError(directory.name)
        command = [cli(), "map", "init", template, str(directory), "--template", template]
        chosen = ["template"]
    elif export:
        if export not in sh.services.export.KINDS or not body:
            raise srv.errors.UnknownBuildStepError([export], list(sh.services.export.KINDS))
        target = directory / EXPORTS / "{}-{}".format(body, export)
        command = [cli(), "map", "export", str(directory), export, "--to", str(target), "--body", body, "--overwrite"]
        chosen = ["export"]
        if snapshot is not None:
            command += ["--snapshot", snapshot]
    elif repaint_texture:
        command = [cli(), "map", "texture", str(directory), "--overwrite"]
        chosen = ["texture"]
        if snapshot is not None:
            command += ["--snapshot", snapshot]
    elif snapshot_at is not None or remove_snapshot is not None:
        if not body or (snapshot_at is not None and remove_snapshot is not None):
            raise srv.errors.UnknownBuildStepError(["snapshot"], ["snapshot_at or remove_snapshot, with a body"])
        given = ["--at", str(snapshot_at)] if snapshot_at is not None else ["--remove", remove_snapshot]
        command = [cli(), "map", "snapshot", str(directory), *given, "--body", body]
        chosen = ["snapshot"]
    elif extend is not None:
        if not body or extend == 0:
            raise srv.errors.UnknownBuildStepError(["extend"], ["extend by whole Myr other than 0, with a body"])
        command = [cli(), "map", "extend", str(directory), "--duration", str(extend), "--body", body]
        command += ["--remove-snapshots"] if remove_snapshots else []
        chosen = ["extend"]
    elif next_snapshot:
        command, chosen = [cli(), "map", "next-snapshot", str(directory)], ["next-snapshot"]
    elif plates:
        command, chosen = [cli(), "map", "plates", str(directory), "--overwrite"], [
            "plates"
        ]
    else:
        command, chosen = _build(directory, _checked(steps)), steps
        if snapshot is not None:
            command += ["--snapshot", snapshot]
    with _starting:
        active = running()
        if active:
            raise srv.errors.JobRunningError(active.id)
        srv.previews.stop_all()
        process = subprocess.Popen(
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
                "SHAMASH_LOG_LEVEL": "DEBUG" if verbose else "INFO",
            },
            **OWN_PROCESS_GROUP,
        )
        job = Job(next(_ids), chosen, process, verbose=verbose)
        _jobs[job.id] = job
    threading.Thread(target=_read, args=(job,), daemon=True).start()
    sh.logger.info("Job %d started: %s", job.id, " ".join(command))
    return job


def _event(line: str, level: str) -> Dict[str, Any]:
    record = sh.utils.parse_record(line)
    level, message = record or (level if level in LOUD else "DEBUG", line)
    step = STEP.match(message)
    if step:
        return {
            "type": "step",
            "number": int(step[1]),
            "total": int(step[2]),
            "label": step[3],
        }
    part = PART.match(message)
    if part:
        return {
            "type": "progress",
            "done": int(part[1]),
            "total": int(part[2]),
            "label": part[3],
        }
    return {"type": "log", "level": level, "message": message}


def events(lines, verbose: bool) -> Iterator[Dict[str, Any]]:
    level = "INFO"
    for line in lines:
        event = _event(line.rstrip(), level)
        level = event.get("level", "INFO")
        if verbose or event.get("level") != "DEBUG":
            yield event


def _read(job: Job) -> None:
    for event in events(job.process.stdout, job.verbose):
        job.events.append(event)
    job.exit_code = job.process.wait()
    job.ended = time.time()
    state = SUCCEEDED if job.exit_code == 0 else FAILED
    job.state = CANCELLED if job.cancelled else state
    job.events.append({"type": "done", "state": job.state, "exit_code": job.exit_code})
    sh.logger.info("Job %d %s (exit code %s)", job.id, job.state, job.exit_code)


def find(job_id: int) -> Job:
    if job_id not in _jobs:
        raise srv.errors.JobNotFoundError(job_id)
    return _jobs[job_id]


def jobs() -> List[Dict[str, Any]]:
    return [job.describe() for job in reversed(_jobs.values())]


async def follow(job: Job, after: int) -> AsyncIterator[tuple[int, Dict[str, Any]]]:
    sent = after
    while True:
        waiting = job.events[sent:]
        for event in waiting:
            sent += 1
            yield sent, event
        if waiting and waiting[-1]["type"] == "done":
            return
        if not waiting and sent >= len(job.events) and job.state != RUNNING:
            return
        await asyncio.sleep(POLL_SECONDS)


def _stop(job: Job) -> None:
    job.cancelled = True
    kill_group(job.process)


def kill_group(process: subprocess.Popen) -> None:
    if WINDOWS:
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    else:
        os.killpg(process.pid, signal.SIGTERM)


def cancel(job_id: int) -> Job:
    job = find(job_id)
    if job.state != RUNNING:
        raise srv.errors.JobNotRunningError(job.id, job.state)
    _stop(job)
    return job


def stop_all() -> None:
    active = running()
    if active:
        _stop(active)
        active.process.wait()
