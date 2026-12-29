import json
import re
import stat
import subprocess
from pathlib import Path

import pytest

from apple_reminders_mcp import dump, reminders, server

FAKE_HELPER = Path("/fake/reminders-helper")
REAL_HELPER = reminders._helper

SAMPLE = [
    {"id": "1", "list": "Work", "name": "Call the printer", "body": "Quote is in the shared mailbox",
     "url": None, "completed": False, "due": None, "priority": 0,
     "created": None, "modified": None, "completed_at": None},
    {"id": "2", "list": "Shopping", "name": "Orchid bark", "body": "",
     "url": None, "completed": True, "due": None, "priority": 0,
     "created": None, "modified": None, "completed_at": None},
]


@pytest.fixture(autouse=True)
def no_build(monkeypatch):
    monkeypatch.setattr(reminders, "_helper", lambda: FAKE_HELPER)


def fake_run(stdout="", stderr="", code=0):
    def _run(cmd, **kwargs):
        assert cmd[0] == str(FAKE_HELPER)
        return subprocess.CompletedProcess(cmd, code, stdout, stderr)
    return _run


def test_get_reminders_passes_args(monkeypatch):
    seen = {}

    def _run(cmd, **kwargs):
        seen["args"] = cmd[1:]
        return subprocess.CompletedProcess(cmd, 0, json.dumps(SAMPLE), "")

    monkeypatch.setattr(subprocess, "run", _run)
    assert reminders.get_reminders("Work", include_completed=True) == SAMPLE
    assert seen["args"] == ["reminders", "Work", "1"]


def test_search_matches_title_and_body(monkeypatch):
    monkeypatch.setattr(subprocess, "run", fake_run(json.dumps(SAMPLE)))
    assert [r["id"] for r in reminders.search("MAILBOX")] == ["1"]
    assert [r["id"] for r in reminders.search("orchid")] == ["2"]
    assert reminders.search("   ") == []


def test_permission_error_is_explained(monkeypatch):
    monkeypatch.setattr(subprocess, "run", fake_run(stderr="Not authorized", code=3))
    with pytest.raises(reminders.RemindersError, match="Privacy & Security"):
        reminders.list_lists()


def test_missing_list(monkeypatch):
    monkeypatch.setattr(subprocess, "run", fake_run(stderr='Can\'t get list "Nope".', code=4))
    with pytest.raises(reminders.RemindersError, match="not found"):
        reminders.get_reminders("Nope")


def test_bad_json(monkeypatch):
    monkeypatch.setattr(subprocess, "run", fake_run("not json"))
    with pytest.raises(reminders.RemindersError, match="isn't JSON"):
        reminders.list_lists()


def test_limit_is_capped(monkeypatch):
    monkeypatch.setattr(subprocess, "run", fake_run(json.dumps(SAMPLE)))
    out = server.get_reminders(limit=1)
    assert out["total"] == 2 and out["returned"] == 1 and len(out["reminders"]) == 1


def test_tools_are_read_only():
    tools = server.mcp._tool_manager.list_tools()
    assert {t.name for t in tools} == {"list_reminder_lists", "get_reminders", "search_reminders"}
    assert all(t.annotations and t.annotations.readOnlyHint for t in tools)


def test_swift_source_ships_inside_the_package():
    assert reminders.SOURCE.parent.parent == Path(reminders.__file__).resolve().parent
    assert reminders.SOURCE.exists()


def test_helper_is_built_once_then_cached(monkeypatch, tmp_path):
    builds = []

    def _run(cmd, **kwargs):
        builds.append(cmd)
        Path(cmd[-1]).write_text("binary")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(reminders, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(reminders.shutil, "which", lambda _: "/usr/bin/swiftc")
    monkeypatch.setattr(subprocess, "run", _run)
    first = REAL_HELPER()
    assert first.exists() and REAL_HELPER() == first
    assert len(builds) == 1
    assert [p.name for p in first.parent.iterdir()] == [first.name]  # no half-built files left


def test_missing_compiler_is_explained(monkeypatch, tmp_path):
    monkeypatch.setattr(reminders, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(reminders.shutil, "which", lambda _: None)
    with pytest.raises(reminders.RemindersError, match="xcode-select --install"):
        REAL_HELPER()


def test_swift_helper_never_writes():
    """EventKit changes reminders only through save, remove and commit. None may appear."""
    source = reminders.SOURCE.read_text()
    assert not re.search(r"\.(save|remove|commit)\w*\(", source)


def test_export_is_private(tmp_path):
    target = tmp_path / "export" / "reminders.json"
    target.parent.mkdir()
    target.write_text("old")
    target.chmod(0o644)
    dump.write_private(target, "[]")
    assert target.read_text() == "[]"
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
