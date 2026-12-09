"""Keys for the AJOLOCODE fork's online sources (DeepSeek...), never in the code or in Git.

A value comes from the environment first, then from the first `.env` file that has it:
- next to the program: the repo's folder when running from code, the .exe's folder when packaged;
- ~/.ajolomonitor/.env, shared by both.
The files are read again on every lookup (sources ask at most once a minute), so a key added
or changed while AjoloMonitor runs is picked up without restarting it.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterable, Optional


def env_files() -> list[Path]:
    if getattr(sys, "frozen", False):  # a packaged executable (PyInstaller)
        here = Path(sys.executable).resolve().parent
    else:
        here = Path(__file__).resolve().parent.parent
    return [here / ".env", Path.home() / ".ajolomonitor" / ".env"]


def parse(text: str) -> dict[str, str]:
    """KEY=value lines; blank lines, # comments and an optional `export ` are allowed."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key.strip():
            values[key.strip()] = value
    return values


def get(name: str, files: Optional[Iterable[Path]] = None) -> Optional[str]:
    """The value of `name`, or None when it's missing or empty everywhere."""
    value = os.environ.get(name, "").strip()
    if value:
        return value
    for path in env_files() if files is None else files:
        try:
            value = parse(path.read_text(encoding="utf-8-sig")).get(name, "").strip()
        except (OSError, UnicodeDecodeError):
            continue
        if value:
            return value
    return None
