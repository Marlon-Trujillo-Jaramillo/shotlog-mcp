"""shotlog MCP server: capture macOS/Windows windows into a numbered, captioned evidence log."""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .backends import CaptureError, get_backend
from .store import Store

mcp = FastMCP("shotlog")
store = Store()


# user/host/remote_dir reach scp: nothing that could be read as an option ("-o ProxyCommand=…"
# runs local commands) or as shell syntax on the remote side.
_SAFE_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]*")
_SAFE_DIR = re.compile(r"[A-Za-z0-9_~][A-Za-z0-9._/~-]*")
_SCP_TIMEOUT = 120

_NOT_SUPPORTED = {"error": "Window capture needs macOS or Windows. Other tools (captions, remote pull, report) still work."}


def _backend():
    """Resolved on every call so tests can swap it."""
    return get_backend()


def _windows() -> list[dict]:
    return _backend().list_windows()


@mcp.tool()
def list_windows() -> list[dict]:
    """List visible windows (id, app, title, size). The first one is the front-most."""
    if _backend() is None:
        return [_NOT_SUPPORTED]
    return _windows()


@mcp.tool()
def save_screenshot(
    name: str,
    app: str = "",
    title_contains: str = "",
    activity: str = "",
    command: str = "",
    result: str = "",
) -> dict:
    """Capture ONE macOS or Windows window and save it numbered in the shotlog folder.

    - name: short slug, e.g. "step1_install".
    - app / title_contains: pick the window (e.g. app="Terminal"). Empty = front-most window.
    - activity / command / result: caption stored in the manifest and used by export_report.
    """
    backend = _backend()
    if backend is None:
        return _NOT_SUPPORTED
    wins = backend.list_windows()
    if app:
        wins = [w for w in wins if app.lower() in w["app"].lower()]
    if title_contains:
        wins = [w for w in wins if title_contains.lower() in w["title"].lower()]
    if not wins:
        return {"error": "Window not found. Call list_windows to see what is available."}
    win = wins[0]
    try:
        path = store.next_path(name)
        backend.capture(win, path)
        entry = store.register(path, f"{backend.name}:{win['app']} — {win['title']}",
                               activity, command, result)
    except CaptureError as e:
        return {"error": str(e), "detail": e.detail}
    except OSError as e:
        return {"error": f"Cannot write to the shotlog folder: {e}"}
    return {"path": str(path), **entry}


@mcp.tool()
def pull_remote_screenshots(
    host: str,
    user: str,
    remote_dir: str = "Pictures/Screenshots",
    prefix: str = "remote",
) -> dict:
    """Fetch new PNG screenshots from another machine over SCP (e.g. a Windows laptop where
    Win+PrtScn saves to Pictures\\Screenshots) and add them to the log.
    Requires an SSH server on that machine and key-based auth (no password prompt)."""
    if not (_SAFE_NAME.fullmatch(user) and _SAFE_NAME.fullmatch(host)
            and _SAFE_DIR.fullmatch(remote_dir) and ".." not in remote_dir.split("/")):
        return {"error": "Invalid host, user or remote_dir: use letters, digits, '.', '_', '-' "
                         "(and '/' in remote_dir); they cannot start with '-'."}
    tmp = Path(tempfile.mkdtemp(prefix="_remote_", dir=store.base))
    try:
        r = subprocess.run(
            ["scp", "-p", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
             "-o", "ProxyCommand=none", "--",
             f"{user}@{host}:{remote_dir}/*.png", str(tmp)],
            capture_output=True, text=True, timeout=_SCP_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        for f in tmp.glob("*.png"):
            f.unlink()
        tmp.rmdir()
        return {"error": f"scp took more than {_SCP_TIMEOUT} s and was stopped."}
    if r.returncode != 0:
        for f in tmp.glob("*.png"):
            f.unlink()
        tmp.rmdir()
        if "No such file" in r.stderr or "no matches" in r.stderr.lower():
            return {"new": [], "total": 0, "note": f"No PNG files in {remote_dir}."}
        return {"error": "scp failed", "detail": r.stderr.strip()}

    known = {(e.get("source"), e.get("original"), e.get("original_size"))
             for e in store.load()}
    source = f"remote:{host}"
    new = []
    for f in sorted(tmp.glob("*.png"), key=lambda p: p.stat().st_mtime):
        size = str(f.stat().st_size)
        if (source, f.name, size) in known:
            f.unlink()
            continue
        dest = store.next_path(f"{prefix}_{f.stem}")
        f.rename(dest)
        store.register(dest, source, original=f.name, original_size=size)
        new.append(dest.name)
    tmp.rmdir()
    return {"new": new, "total": len(new)}


@mcp.tool()
def update_caption(file: str, activity: str = "", command: str = "", result: str = "") -> dict:
    """Fill in or fix the caption (activity, command, result) of a saved screenshot."""
    entry = store.update(file, activity=activity, command=command, result=result)
    return entry or {"error": f"{file} is not in the manifest"}


@mcp.tool()
def list_screenshots() -> list[dict]:
    """List every logged screenshot with its caption, in order."""
    return store.load()


@mcp.tool()
def export_report(title: str = "Screenshots") -> dict:
    """Write report.md in the shotlog folder: every screenshot with its caption, in order.
    Convert it to PDF/DOCX with any tool (e.g. pandoc)."""
    return {"path": str(store.export_markdown(title))}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
