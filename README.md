# shotlog-mcp

**Let your AI assistant take the screenshots for your report.**

An [MCP](https://modelcontextprotocol.io) server for macOS and Windows. It captures a specific window, saves it with a sequential number and a caption (activity, command, result), and puts everything together into a Markdown report you can turn into a PDF.

It was built for a university OS lab where every step had to be backed by a screenshot, on a Mac and a Windows laptop at the same time. It works the same way for QA evidence, tutorials, runbooks and bug reports.

[Leer en español](README.es.md)

**Version status:** [0.1.1 is on PyPI](https://pypi.org/project/shotlog-mcp/) (macOS capture). This repository is at **0.2.0, not yet published to PyPI**: it adds Windows window capture (not yet tested on a real Windows machine), Markdown escaping in reports and a broader test suite (38 tests). Until 0.2.0 is released, install from the repository to get it (see [Install](#install)).

![shotlog demo: the assistant captures a Terminal window as step 1 and exports the report](https://raw.githubusercontent.com/Marlon-Trujillo-Jaramillo/shotlog-mcp/main/docs/demo.gif)

<!-- mcp-name: io.github.Marlon-Trujillo-Jaramillo/shotlog-mcp -->

## What it does

| Tool | Description |
|---|---|
| `list_windows` | Lists the visible windows (app, title, size). |
| `save_screenshot` | Captures **one** window, picked by app and/or title (front-most by default), and saves it as `001_name.png` together with its caption. |
| `update_caption` | Fills in or fixes the caption afterwards. |
| `list_screenshots` | Shows the log in order. |
| `pull_remote_screenshots` | Fetches new screenshots from another machine (e.g. Windows' `Pictures\Screenshots`) over SCP and numbers them in the same sequence. |
| `export_report` | Writes `report.md`: every screenshot with its caption, in order. |

Then just ask: *"Run `ssh -V` in the terminal, take a screenshot of it and caption it as step 3."*

## Install

Requires macOS or Windows 10/11, Python 3.11+ and [uv](https://docs.astral.sh/uv/).

**Claude Code**

```bash
claude mcp add shotlog -- uvx shotlog-mcp
```

**Claude Desktop / other MCP clients**

```json
{
  "mcpServers": {
    "shotlog": { "command": "uvx", "args": ["shotlog-mcp"] }
  }
}
```

**Latest from this repository (0.2.0, unreleased)**

```bash
claude mcp add shotlog -- uvx --from git+https://github.com/Marlon-Trujillo-Jaramillo/shotlog-mcp shotlog-mcp
```

The first capture needs the **Screen Recording** permission for the app that runs the server (Terminal, iTerm, VS Code, Claude…): *System Settings → Privacy & Security → Screen Recording*.

### Windows

Windows support is part of **0.2.0, which is in this repository but not on PyPI yet**, so install it from the repository (command above). It has only been exercised with a fake backend in CI, **not on a real Windows machine yet**. No extra packages are installed: windows are listed and captured with the Win32 API through `ctypes` (`EnumWindows`, `PrintWindow`). `app` matches the executable name without `.exe` (e.g. `app="WindowsTerminal"`, `app="notepad"`).

Limitations on Windows:
- Minimized windows, tool windows and windows on other virtual desktops are not listed or captured.
- Windows that draw with some GPU surfaces, DRM-protected content, and elevated (administrator) apps when the server is not elevated may come out black or fail.
- Only the window itself is captured, not what overlaps it. Multi-monitor setups with different DPI scaling are untested.
- Linux is not supported for window capture (the other tools still work).

## Configuration

| Variable | Default | |
|---|---|---|
| `SHOTLOG_DIR` | `~/shotlog` | Where screenshots, `manifest.json` and `report.md` are saved. |

Use one folder per project: `claude mcp add shotlog -e SHOTLOG_DIR=~/lab3/shots -- uvx shotlog-mcp`

### Remote screenshots (optional)

To use `pull_remote_screenshots`, the other machine needs an SSH server (on Windows: *Settings → Optional features → OpenSSH Server*) and key-based login from your Mac, so that no password is asked for.

## Report to PDF

```bash
cd ~/shotlog && pandoc report.md -o report.pdf
```

## Development

```bash
uv run --group dev pytest
```

38 tests. They use a fake capture backend, so they run on Linux, macOS and Windows without a display (this does not replace trying real captures on Windows).

## License

MIT
