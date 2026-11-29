import struct
import sys
import zlib

import pytest

from shotlog_mcp import backends
from shotlog_mcp.png import encode_bgra


def test_png_roundtrip():
    # 2x1: blue pixel then red pixel (BGRA)
    png = encode_bgra(2, 1, bytes([255, 0, 0, 255, 0, 0, 255, 255]))
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    pos, chunks = 8, {}
    while pos < len(png):
        (n,) = struct.unpack(">I", png[pos:pos + 4])
        kind = png[pos + 4:pos + 8]
        data = png[pos + 8:pos + 8 + n]
        assert struct.unpack(">I", png[pos + 8 + n:pos + 12 + n])[0] == zlib.crc32(kind + data)
        chunks[kind] = data
        pos += 12 + n
    assert struct.unpack(">IIBBBBB", chunks[b"IHDR"]) == (2, 1, 8, 2, 0, 0, 0)
    assert zlib.decompress(chunks[b"IDAT"]) == bytes([0, 0, 0, 255, 255, 0, 0])


def test_png_rejects_bad_buffer():
    with pytest.raises(ValueError):
        encode_bgra(2, 2, b"\x00" * 4)


@pytest.mark.parametrize("platform,cls", [("darwin", "MacBackend")])
def test_get_backend_mac(monkeypatch, platform, cls):
    monkeypatch.setattr(sys, "platform", platform)
    assert type(backends.get_backend()).__name__ == cls


def test_get_backend_linux_is_none(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert backends.get_backend() is None


def test_get_backend_windows_uses_windows_backend(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(backends, "WindowsBackend", lambda: "win")
    assert backends.get_backend() == "win"


def test_importing_package_does_not_need_os_modules():
    import importlib
    import shotlog_mcp.backends as b
    importlib.reload(b)  # no Quartz / ctypes.windll at import time


def test_mac_capture_failure_raises(monkeypatch, tmp_path):
    class R:
        returncode, stderr = 1, "denied"

    monkeypatch.setattr(backends.subprocess, "run", lambda *a, **k: R())
    with pytest.raises(backends.CaptureError) as e:
        backends.MacBackend().capture({"id": 5}, tmp_path / "x.png")
    assert e.value.detail == "denied" and "Screen Recording" in str(e.value)


def test_mac_capture_success(monkeypatch, tmp_path):
    out = tmp_path / "x.png"

    def run(cmd, **k):
        assert "-l5" in cmd
        out.write_bytes(b"png")

        class R:
            returncode, stderr = 0, ""
        return R()

    monkeypatch.setattr(backends.subprocess, "run", run)
    backends.MacBackend().capture({"id": 5}, out)


@pytest.mark.skipif(sys.platform != "win32", reason="Win32 only")
def test_windows_list_windows_smoke():
    wins = backends.WindowsBackend().list_windows()
    assert isinstance(wins, list)
    for w in wins:
        assert {"id", "app", "title", "size"} <= set(w)
