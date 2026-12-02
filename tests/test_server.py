import pytest

from fakes import FakeBackend
from shotlog_mcp import server
from shotlog_mcp.store import Store


@pytest.fixture
def env(tmp_path, monkeypatch):
    backend = FakeBackend()
    monkeypatch.setattr(server, "store", Store(tmp_path))
    monkeypatch.setattr(server, "_backend", lambda: backend)
    return backend, tmp_path


def test_list_windows(env):
    assert [w["app"] for w in server.list_windows()] == ["Terminal", "Notepad"]


def test_unsupported_os(monkeypatch):
    monkeypatch.setattr(server, "_backend", lambda: None)
    assert "error" in server.list_windows()[0]
    assert "error" in server.save_screenshot("x")


def test_sequential_numbering_and_caption(env):
    backend, tmp = env
    a = server.save_screenshot("one", activity="Step 1", command="ls", result="ok")
    b = server.save_screenshot("two")
    assert a["file"] == "001_one.png" and b["file"] == "002_two.png"
    assert a["activity"] == "Step 1" and a["command"] == "ls" and a["source"].startswith("fake:Terminal")
    assert [e["file"] for e in server.list_screenshots()] == ["001_one.png", "002_two.png"]
    assert (tmp / "001_one.png").exists()


def test_default_is_frontmost(env):
    backend, _ = env
    server.save_screenshot("x")
    assert backend.captured == [1]


def test_pick_by_app_and_title_case_insensitive(env):
    backend, _ = env
    server.save_screenshot("a", app="NOTE")
    server.save_screenshot("b", title_contains="SSH")
    server.save_screenshot("c", app="terminal", title_contains="host")
    assert backend.captured == [2, 1, 1]


def test_window_not_found_registers_nothing(env):
    r = server.save_screenshot("x", app="Nope")
    assert "Window not found" in r["error"]
    assert server.list_screenshots() == []


def test_no_windows_at_all(env):
    backend, _ = env
    backend.windows = []
    assert "error" in server.save_screenshot("x")


def test_capture_failure_is_reported_and_not_logged(env):
    backend, tmp = env
    backend.fail = "permission denied"
    r = server.save_screenshot("x")
    assert r == {"error": "permission denied", "detail": "detail text"}
    assert server.list_screenshots() == []


def test_unwritable_folder(env, monkeypatch):
    backend, _ = env

    def boom(self, name):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Store, "next_path", boom)
    r = server.save_screenshot("x")
    assert "Cannot write" in r["error"]


def test_update_caption_merges_and_keeps_existing(env):
    server.save_screenshot("x", activity="A", command="c1")
    e = server.update_caption("001_x.png", result="done")
    assert (e["activity"], e["command"], e["result"]) == ("A", "c1", "done")
    assert server.list_screenshots()[0]["result"] == "done"


def test_update_caption_unknown_file(env):
    assert "not in the manifest" in server.update_caption("zzz.png", activity="a")["error"]


def test_export_report_order_and_content(env):
    server.save_screenshot("a", activity="First", command="echo 1")
    server.save_screenshot("b", activity="Second", result="fine")
    md = open(server.export_report("Lab")["path"], encoding="utf-8").read()
    assert md.startswith("# Lab")
    assert md.index("First") < md.index("Second")
    assert "echo 1" in md and "fine" in md and "](001_a.png)" in md


def test_unwritable_store_dir_raises_on_init(tmp_path):
    ro = tmp_path / "ro"
    ro.mkdir()
    ro.chmod(0o500)
    try:
        import os
        if os.access(ro, os.W_OK):
            pytest.skip("running as a user that ignores permissions")
        with pytest.raises(PermissionError):
            Store(ro / "child")
    finally:
        ro.chmod(0o700)


@pytest.mark.parametrize(
    "host,user,remote_dir",
    [
        ("laptop", "-oProxyCommand=touch /tmp/pwned", "Pictures/Screenshots"),
        ("-oProxyCommand=sh", "ana", "Pictures/Screenshots"),
        ("laptop name", "ana", "Pictures/Screenshots"),
        ("laptop", "ana", "Pictures; rm x"),
    ],
)
def test_remote_pull_rejects_unsafe_arguments_without_running_scp(env, monkeypatch, host, user, remote_dir):
    calls = []
    monkeypatch.setattr(server.subprocess, "run", lambda *a, **k: calls.append(a))

    result = server.pull_remote_screenshots(host=host, user=user, remote_dir=remote_dir)

    assert "error" in result
    assert calls == []


def test_remote_pull_ends_options_and_sets_a_timeout(env, monkeypatch):
    seen = {}

    class Done:
        returncode = 0
        stderr = ""

    def fake_run(args, **kwargs):
        seen["args"], seen["kwargs"] = args, kwargs
        return Done()

    monkeypatch.setattr(server.subprocess, "run", fake_run)

    server.pull_remote_screenshots(host="laptop.local", user="ana", remote_dir="Pictures/Screenshots")

    assert seen["args"][-3] == "--"
    assert seen["args"][-2] == "ana@laptop.local:Pictures/Screenshots/*.png"
    assert "ProxyCommand=none" in seen["args"]
    assert seen["kwargs"]["timeout"] > 0


def test_remote_pull_timeout_is_reported(env, monkeypatch):
    def slow(args, **kwargs):
        raise server.subprocess.TimeoutExpired(args, kwargs.get("timeout"))

    monkeypatch.setattr(server.subprocess, "run", slow)

    assert "error" in server.pull_remote_screenshots(host="laptop", user="ana")
