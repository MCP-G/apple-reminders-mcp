"""Read Apple Reminders through a small EventKit helper (Swift).

Why not osascript/JXA: the Reminders scripting dictionary leaves out every list that sits
inside a list group, so whole lists went missing. EventKit returns all of them, and it is
much faster.

The helper is compiled from ``swift/RemindersHelper.swift`` on first use (needs ``swiftc``,
which ships with the Xcode command line tools) into ``~/Library/Caches/apple-reminders-mcp``.
The file name carries a hash of the source, so an upgrade always gets a fresh build.

Read-only: nothing in this module creates, completes or deletes reminders.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

SOURCE = Path(__file__).resolve().parent / "swift" / "RemindersHelper.swift"
CACHE_DIR = Path.home() / "Library" / "Caches" / "apple-reminders-mcp"

PERMISSION_HINT = (
    "macOS blocked access to Reminders. Open System Settings → Privacy & Security → "
    "Reminders and allow the app that runs this server (e.g. Claude, Terminal or python3), "
    "then try again."
)


class RemindersError(RuntimeError):
    """Raised when the helper fails or returns something we can't read."""


def _helper() -> Path:
    """Path to the compiled helper, building it from source if this version isn't built yet."""
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:12]
    helper = CACHE_DIR / f"reminders-helper-{digest}"
    if helper.exists():
        return helper
    swiftc = shutil.which("swiftc")
    if not swiftc:
        raise RemindersError(
            "The Reminders helper isn't built yet and swiftc isn't available. Install the "
            "Xcode command line tools (xcode-select --install) and try again."
        )
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    # Build beside the target, then rename: two servers starting at once can't run half a file.
    building = CACHE_DIR / f".{helper.name}.{os.getpid()}"
    try:
        proc = subprocess.run(
            [swiftc, "-O", str(SOURCE), "-o", str(building)],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        if proc.returncode != 0:
            raise RemindersError(f"Couldn't build the Reminders helper: {proc.stderr.strip()}")
        building.replace(helper)
    except subprocess.TimeoutExpired as exc:
        raise RemindersError("Building the Reminders helper took longer than 5 minutes.") from exc
    finally:
        building.unlink(missing_ok=True)
    return helper


def _run(args: list[str], timeout: float = 120) -> Any:
    try:
        proc = subprocess.run(
            [str(_helper()), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RemindersError(f"Reminders took longer than {timeout:.0f}s to answer.") from exc

    if proc.returncode != 0:
        err = proc.stderr.strip()
        if proc.returncode == 3 or "Not authorized" in err:
            raise RemindersError(PERMISSION_HINT)
        if proc.returncode == 4 or "Can't get" in err:
            raise RemindersError(f"Reminders list not found ({err}).")
        raise RemindersError(err or f"reminders-helper exited with code {proc.returncode}.")
    try:
        return json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise RemindersError("Reminders returned output that isn't JSON.") from exc


def list_lists() -> list[dict[str, Any]]:
    """All reminder lists (including lists inside groups) with total and open counts."""
    return _run(["lists"])


def get_reminders(list_name: str | None = None, include_completed: bool = False) -> list[dict[str, Any]]:
    """Reminders from one list (or every list), open only unless include_completed."""
    return _run(["reminders", list_name or "", "1" if include_completed else "0"])


def search(query: str, include_completed: bool = False) -> list[dict[str, Any]]:
    """Case-insensitive match on reminder title and notes, across every list."""
    q = query.casefold().strip()
    if not q:
        return []
    return [
        r
        for r in get_reminders(None, include_completed)
        if q in r.get("name", "").casefold() or q in r.get("body", "").casefold()
    ]
