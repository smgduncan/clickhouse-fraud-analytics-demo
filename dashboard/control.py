"""Local presenter controls communicated to a narrow host-side worker."""

import os
import time
from pathlib import Path

from generator.config import ROOT


CONTROL = ROOT / ".runtime/ui-control"
ACTIONS = {"start", "pause", "restore"}


def worker_state(directory: Path = CONTROL):
    try:
        online = time.time() - (directory / "heartbeat").stat().st_mtime < 5
    except OSError:
        online = False
    try:
        state = (directory / "status").read_text().strip()
    except OSError:
        state = ""
    return {
        "online": online,
        "state": state,
        "pending": (directory / "request").exists() or (directory / "processing").exists(),
        "reset_enabled": (directory / "reset-enabled").exists(),
    }


def request_action(action: str, directory: Path = CONTROL):
    if action not in ACTIONS:
        raise ValueError("Unsupported demo control")
    state = worker_state(directory)
    if not state["online"]:
        raise RuntimeError("Local demo controller is unavailable. Ask Dot to prepare the demo again.")
    if state["pending"]:
        raise RuntimeError("A demo action is already in progress.")
    if action == "restore" and not state["reset_enabled"]:
        raise RuntimeError("No verified baseline snapshot is configured.")
    try:
        fd = os.open(directory / "request", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise RuntimeError("A demo action is already queued.") from exc
    with os.fdopen(fd, "w") as request:
        request.write(action + "\n")
