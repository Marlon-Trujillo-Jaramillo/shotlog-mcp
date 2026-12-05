import subprocess

import pytest

from shotlog_mcp import server
from shotlog_mcp.store import Store


@pytest.fixture
def store(tmp_path, monkeypatch):
    s = Store(tmp_path)
    monkeypatch.setattr(server, "store", s)
    return s


@pytest.mark.parametrize(
    "host,user,remote_dir",
    [
        ("laptop", "-oProxyCommand=touch /tmp/pwned", "Pictures/Screenshots"),
        ("-oProxyCommand=sh", "ana", "Pictures/Screenshots"),
        ("laptop name", "ana", "Pictures/Screenshots"),
        ("laptop", "ana", "Pictures; rm x"),
        ("laptop", "ana", "../../etc"),
    ],
)
def test_rejects_unsafe_arguments_without_running_scp(store, monkeypatch, host, user, remote_dir):
    calls = []
    monkeypatch.setattr(server.subprocess, "run", lambda *a, **k: calls.append(a))

    result = server.pull_remote_screenshots(host=host, user=user, remote_dir=remote_dir)

    assert "error" in result
    assert calls == []


def test_ends_options_and_sets_a_timeout(store, monkeypatch):
    seen = {}

    class Done:
        returncode = 0
        stderr = ""

    def fake_run(args, **kwargs):
        seen["args"], seen["kwargs"] = args, kwargs
        return Done()

    monkeypatch.setattr(server.subprocess, "run", fake_run)

    assert server.pull_remote_screenshots(host="laptop.local", user="ana") == {"new": [], "total": 0}
    assert seen["args"][-3] == "--"
    assert seen["args"][-2] == "ana@laptop.local:Pictures/Screenshots/*.png"
    assert "ProxyCommand=none" in seen["args"]
    assert seen["kwargs"]["timeout"] > 0
    assert not any(store.base.glob("_remote_*")), "the temp folder is removed"


def test_timeout_is_reported(store, monkeypatch):
    def slow(args, **kwargs):
        raise subprocess.TimeoutExpired(args, kwargs.get("timeout"))

    monkeypatch.setattr(server.subprocess, "run", slow)

    assert "error" in server.pull_remote_screenshots(host="laptop", user="ana")
