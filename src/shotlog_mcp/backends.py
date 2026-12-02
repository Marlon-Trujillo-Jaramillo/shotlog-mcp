"""Platform capture backends. Each returns plain data so the server stays OS-agnostic.

Backend contract:
    list_windows() -> list[dict]   # id, app, title, size; front-most first
    capture(win: dict, path: Path) -> None   # writes a PNG, raises CaptureError on failure
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .png import encode_bgra


class CaptureError(RuntimeError):
    def __init__(self, message: str, detail: str = "") -> None:
        super().__init__(message)
        self.detail = detail


# -- macOS ------------------------------------------------------------------
class MacBackend:
    name = "mac"

    def list_windows(self) -> list[dict]:
        import Quartz  # imported lazily so the server starts anywhere

        opts = Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
        out = []
        for w in Quartz.CGWindowListCopyWindowInfo(opts, Quartz.kCGNullWindowID) or []:
            if w.get("kCGWindowLayer", 1) != 0:
                continue
            b = w.get("kCGWindowBounds", {})
            if b.get("Width", 0) < 200 or b.get("Height", 0) < 150:
                continue
            out.append({
                "id": int(w["kCGWindowNumber"]),
                "app": w.get("kCGWindowOwnerName", ""),
                "title": w.get("kCGWindowName", "") or "",
                "size": f"{int(b['Width'])}x{int(b['Height'])}",
            })
        return out

    def capture(self, win: dict, path: Path) -> None:
        try:
            r = subprocess.run(
                ["screencapture", "-x", "-o", f"-l{win['id']}", str(path)],
                capture_output=True, text=True, timeout=30,
            )
        except subprocess.TimeoutExpired as e:
            raise CaptureError("screencapture took more than 30 s and was stopped.", "") from e
        if r.returncode != 0 or not path.exists() or path.stat().st_size == 0:
            raise CaptureError(
                "screencapture failed. Grant 'Screen Recording' permission to your terminal/"
                "MCP host in System Settings > Privacy & Security.",
                r.stderr.strip(),
            )


# -- Windows ----------------------------------------------------------------
class WindowsBackend:
    """Win32 through ctypes (no third-party dependency): EnumWindows to list,
    PrintWindow + GetDIBits to capture, a tiny stdlib PNG encoder to save."""

    name = "windows"

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.ctypes, self.wt = ctypes, wintypes
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
        for fn, res in (
            (self.user32.GetWindowDC, wintypes.HDC),
            (self.gdi32.CreateCompatibleDC, wintypes.HDC),
            (self.gdi32.CreateCompatibleBitmap, wintypes.HBITMAP),
            (self.gdi32.SelectObject, wintypes.HGDIOBJ),
            (self.kernel32.OpenProcess, wintypes.HANDLE),
        ):
            fn.restype = res
        try:
            self.user32.SetProcessDPIAware()  # report physical pixels
        except (AttributeError, OSError):
            pass

    def _app_name(self, hwnd) -> str:
        c, wt = self.ctypes, self.wt
        pid = wt.DWORD()
        self.user32.GetWindowThreadProcessId(hwnd, c.byref(pid))
        h = self.kernel32.OpenProcess(0x1000, False, pid.value)  # QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            buf = c.create_unicode_buffer(1024)
            size = wt.DWORD(len(buf))
            if self.kernel32.QueryFullProcessImageNameW(h, 0, buf, c.byref(size)):
                return Path(buf.value).stem
            return ""
        finally:
            self.kernel32.CloseHandle(h)

    def list_windows(self) -> list[dict]:
        c, wt = self.ctypes, self.wt
        out: list[dict] = []

        @c.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        def visit(hwnd, _):
            if not self.user32.IsWindowVisible(hwnd) or self.user32.IsIconic(hwnd):
                return True
            if self.user32.GetWindowLongW(hwnd, -20) & 0x80:  # WS_EX_TOOLWINDOW
                return True
            cloaked = wt.DWORD()
            self.dwmapi.DwmGetWindowAttribute(hwnd, 14, c.byref(cloaked), c.sizeof(cloaked))
            if cloaked.value:  # hidden UWP shells, other virtual desktops
                return True
            rect = wt.RECT()
            self.user32.GetWindowRect(hwnd, c.byref(rect))
            w, h = rect.right - rect.left, rect.bottom - rect.top
            if w < 200 or h < 150:
                return True
            n = self.user32.GetWindowTextLengthW(hwnd)
            buf = c.create_unicode_buffer(n + 1)
            self.user32.GetWindowTextW(hwnd, buf, n + 1)
            if not buf.value:
                return True
            out.append({"id": int(hwnd), "app": self._app_name(hwnd),
                        "title": buf.value, "size": f"{w}x{h}"})
            return True

        self.user32.EnumWindows(visit, 0)
        return out  # EnumWindows walks the Z order top to bottom: front-most first

    def capture(self, win: dict, path: Path) -> None:
        c, wt = self.ctypes, self.wt
        hwnd = wt.HWND(win["id"])
        rect = wt.RECT()
        if not self.user32.GetWindowRect(hwnd, c.byref(rect)):
            raise CaptureError("The window no longer exists.")
        w, h = rect.right - rect.left, rect.bottom - rect.top
        if w <= 0 or h <= 0:
            raise CaptureError("The window has no visible area (minimized?).")

        class BITMAPINFOHEADER(c.Structure):
            _fields_ = [("biSize", wt.DWORD), ("biWidth", c.c_long), ("biHeight", c.c_long),
                        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", c.c_long),
                        ("biYPelsPerMeter", c.c_long), ("biClrUsed", wt.DWORD),
                        ("biClrImportant", wt.DWORD)]

        info = BITMAPINFOHEADER(c.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        buf = c.create_string_buffer(w * h * 4)
        src = self.user32.GetWindowDC(hwnd)
        mem = self.gdi32.CreateCompatibleDC(src)
        bmp = self.gdi32.CreateCompatibleBitmap(src, w, h)
        old = self.gdi32.SelectObject(mem, bmp)
        try:
            ok = self.user32.PrintWindow(hwnd, mem, 2)  # PW_RENDERFULLCONTENT
            lines = self.gdi32.GetDIBits(mem, bmp, 0, h, buf, c.byref(info), 0)
        finally:
            self.gdi32.SelectObject(mem, old)
            self.gdi32.DeleteObject(bmp)
            self.gdi32.DeleteDC(mem)
            self.user32.ReleaseDC(hwnd, src)
        if not ok or lines != h:
            raise CaptureError("PrintWindow failed for this window (protected or elevated app?).")
        path.write_bytes(encode_bgra(w, h, buf.raw))


def get_backend():
    """Backend for this OS, or None when capture is unsupported (Linux...)."""
    if sys.platform == "darwin":
        return MacBackend()
    if sys.platform == "win32":
        return WindowsBackend()
    return None
