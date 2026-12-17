"""Muse Code (Meta) subscription allowance (AJOLOCODE fork), read with its own CLI: `muse usage --json`.

`usage` is the CLI's documented "Show your subscription allowance (no model turn)": it reads the
allowance of the account signed in on this PC and runs no model turn, so it spends nothing.
No API key or session token is read or stored by AjoloMonitor: the CLI does the asking.

The installer puts a PowerShell launcher (`muse.cmd`, which also checks for updates) next to the
real binary `muse-bin-<version>.exe`; the binary is called directly (no update check, no window),
and found again on each run because an update changes its name.

Runs in its own thread every REFRESH seconds; read() only returns the last result.

Answer (muse 1.4.28):
    {"allowance": {"asOfMs": 1797528380284, "source": "mint", "tier": "Muse Code Everyday Usage",
                   "weekly": {"resetsAtMs": 1797811200000, "usedPercent": 94},
                   "window": {"resetsAtMs": 1797543822000, "usedPercent": 56}},
     "hint": null, "reason": null, "schemaVersion": 1}
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from .config import ALERT_CREDIT_PCT
from .shapes import Json

REFRESH = 120  # seconds; each run takes ~2 s
LOW = float(ALERT_CREDIT_PCT)  # % remaining under which the card turns red (config.py)
COMMAND = ["usage", "--json"]
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_LOGGED_OUT = re.compile(r"sign.?in|log.?in|not authenticated|unauthenticated|credentials|onboard", re.I)
_SPEND_KEYS = ("num_turns", "total_tokens", "total_cost_usd", "cost")


def _install_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Programs" / "muse"


def find_muse(folder: Optional[Path] = None) -> Optional[str]:
    """The real muse binary: the installed version's `muse-bin-<v>.exe`, else the newest one."""
    folder = folder or _install_dir()
    try:
        version = (folder / ".muse-version").read_text(encoding="utf-8").strip()
    except OSError:
        version = ""
    if version and (folder / f"muse-bin-{version}.exe").is_file():
        return str(folder / f"muse-bin-{version}.exe")
    bins = sorted(folder.glob("muse-bin-*.exe"), key=lambda p: p.stat().st_mtime, reverse=True) if folder.is_dir() else []
    if bins:
        return str(bins[0])
    found = shutil.which("muse.exe") or shutil.which("muse")
    return found if found and not found.lower().endswith((".cmd", ".bat", ".ps1")) else None


def _spends(answer: object) -> bool:
    """True if the answer reports turns, tokens or cost anywhere (it never should)."""
    if isinstance(answer, dict):
        for key, value in answer.items():
            if key in _SPEND_KEYS and isinstance(value, (int, float)) and value > 0:
                return True
            if _spends(value):
                return True
    elif isinstance(answer, list):
        return any(_spends(v) for v in answer)
    return False


def _window(data: object, label: str, weekly: bool) -> Optional[Json]:
    if not isinstance(data, dict):
        return None
    try:
        used = float(data["usedPercent"])
    except (KeyError, TypeError, ValueError):
        return None
    at = data.get("resetsAtMs")
    resets = at / 1000.0 if isinstance(at, (int, float)) and at > 86400000 else None
    return {"label": label, "weekly": weekly, "remaining": round(min(max(100.0 - used, 0.0), 100.0), 1),
            "resets_at": resets}


def parse_usage(answer: Json) -> Optional[Json]:
    """The CLI's JSON -> {"plan", "windows": [{"label", "weekly", "remaining", "resets_at"}]}."""
    allowance = answer.get("allowance")
    if not isinstance(allowance, dict):
        return None
    windows = [w for w in (_window(allowance.get("window"), "5 horas", False),
                           _window(allowance.get("weekly"), "Semana", True)) if w]
    if not windows:
        return None
    tier = str(allowance.get("tier") or "")
    plan = re.sub(r"^\s*Muse Code\s*", "", tier).strip() or tier
    return {"plan": plan, "windows": windows}


class MuseSource:
    name = "muse"

    def __init__(self, exe: Optional[str] = None, refresh: float = REFRESH, timeout: float = 60,
                 run: Optional[Callable[[list[str]], str]] = None, background: bool = True,
                 find: Callable[[], Optional[str]] = find_muse) -> None:
        self._find = (lambda: exe) if exe is not None else find
        self.exe = self._find()
        self.refresh_every = refresh
        self.timeout = timeout
        self._run_command = run or self._subprocess
        self.background = background
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self.state = "loading"  # loading | ok | logged_out | error | stopped
        self.plan = ""
        self.windows: list[Json] = []
        self.updated_at: Optional[float] = None  # last good reading
        self.checked_at: Optional[float] = None

    def _subprocess(self, command: list[str]) -> str:
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                timeout=self.timeout, creationflags=_NO_WINDOW)
        return result.stdout or result.stderr

    def refresh(self) -> None:
        """One `muse usage` run. Never raises."""
        if self.state == "stopped":
            return
        self.exe = self._find() or self.exe  # an update renames the binary
        if not self.exe:
            return
        now = time.time()
        try:
            output = self._run_command([self.exe, *COMMAND])
        except (OSError, subprocess.SubprocessError):
            self._set("error", now)
            return
        try:
            answer = json.loads(output)
        except ValueError:
            self._set("logged_out" if _LOGGED_OUT.search(output or "") else "error", now)
            return
        if not isinstance(answer, dict):
            self._set("error", now)
            return
        if _spends(answer):
            self._set("stopped", now)  # should never happen; if it does, never run it again
            return
        parsed = parse_usage(answer)
        if parsed:
            with self._lock:
                self.state, self.plan, self.windows = "ok", parsed["plan"], parsed["windows"]
                self.updated_at = self.checked_at = now
        else:
            text = json.dumps([answer.get("reason"), answer.get("hint"), answer.get("error")])
            self._set("logged_out" if _LOGGED_OUT.search(text) else "error", now)

    def _set(self, state: str, now: float) -> None:
        with self._lock:  # keeps the last good windows: the card shows them with their time
            self.state, self.checked_at = state, now

    def _loop(self) -> None:
        while self.state != "stopped":
            self.refresh()
            time.sleep(self.refresh_every)

    def read(self) -> Json:
        if not self.exe:
            return {"installed": False}
        if self.background and self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="muse-usage", daemon=True)
            self._thread.start()
        with self._lock:
            lowest = min((w["remaining"] for w in self.windows), default=None)
            return {
                "installed": True,
                "name": "Muse Code",
                "state": self.state,
                "plan": self.plan,
                "windows": [dict(w) for w in self.windows],
                "low": lowest is not None and lowest < LOW,
                "updated_at": self.updated_at,
                "checked_at": self.checked_at,
            }
