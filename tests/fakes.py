from pathlib import Path

from shotlog_mcp.backends import CaptureError

PNG = b"\x89PNG\r\n\x1a\nfake"


class FakeBackend:
    name = "fake"

    def __init__(self, windows=None, fail=None):
        self.windows = windows if windows is not None else [
            {"id": 1, "app": "Terminal", "title": "ssh host", "size": "800x600"},
            {"id": 2, "app": "Notepad", "title": "notes.txt", "size": "640x480"},
        ]
        self.fail = fail
        self.captured = []

    def list_windows(self):
        return list(self.windows)

    def capture(self, win, path: Path):
        if self.fail:
            raise CaptureError(self.fail, "detail text")
        path.write_bytes(PNG)
        self.captured.append(win["id"])
