"""Google Antigravity quota (AJOLOCODE fork), read with its own CLI: `agy usage --json`.

`usage` is a CLI subcommand ("Show account quota usage") that reads the quota of the account
signed in on this PC; it runs no agent turn (checked: 0 turns, 0 tokens). No API key, no
Google password, no session token is read or stored by AjoloMonitor: the CLI does the asking.
(The approach Banditboard uses, the language server's local API, needs a token that current
Antigravity versions no longer put on the command line, so it isn't used.)

Runs in its own thread every REFRESH seconds; read() only returns the last result. If an
answer ever reports turns or tokens, the reader turns itself off until AjoloMonitor restarts.

Answer (agy 1.5.24):
    {"status": "SUCCESS", "num_turns": 0, "usage": {"total_tokens": 0, ...},
     "command": {"name": "usage", "data": {"groups": [
        {"name": "Gemini Models", "buckets": [
            {"id": "gemini-weekly", "window": "weekly", "remaining_fraction": 0.9475,
             "reset_time": "2026-12-14T23:27:29Z"},
            {"id": "gemini-5h", "window": "5h", "remaining_fraction": 1, "reset_time": "..."}]},
        {"name": "Claude and GPT models", "buckets": [...]}]}}}
A reset_time of 1970-01-01 means the window isn't running (nothing used yet).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from .config import ALERT_CREDIT_PCT
from .shapes import Json

REFRESH = 120  # seconds; each run takes ~5 s of the agy process
LOW = float(ALERT_CREDIT_PCT)  # % remaining under which the card turns red (config.py)
COMMAND = ["usage", "--json"]
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_LOGGED_OUT = re.compile(r"sign.?in|log.?in|not authenticated|unauthenticated|credentials", re.I)
_SHORT = (("gemini", "Gemini"), ("claude", "Claude / GPT"), ("gpt", "Claude / GPT"))


def find_agy() -> Optional[str]:
    found = shutil.which("agy")
    if found:
        return found
    for name in ("agy.exe", "agy"):  # where the Antigravity CLI installs itself
        path = Path.home() / ".gemini" / "bin" / name
        if path.is_file():
            return str(path)
    return None


def _epoch(text: object) -> Optional[float]:
    if not isinstance(text, str):
        return None
    try:
        at = datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None
    return at if at > 86400 else None  # 1970-01-01: the window hasn't started


def parse_usage(answer: Json) -> list[Json]:
    """The CLI's JSON -> [{"name", "windows": [{"label", "weekly", "remaining", "resets_at"}]}]."""
    data = (answer.get("command") or {}).get("data") or {}
    groups: list[Json] = []
    for group in data.get("groups") or []:
        if not isinstance(group, dict) or not isinstance(group.get("name"), str):
            continue
        windows: list[Json] = []
        for bucket in group.get("buckets") or []:
            if not isinstance(bucket, dict) or bucket.get("disabled"):
                continue
            try:
                remaining = min(max(float(bucket["remaining_fraction"]), 0.0), 1.0) * 100
            except (KeyError, TypeError, ValueError):
                continue
            hint = " ".join(str(bucket.get(k) or "") for k in ("window", "id", "name")).lower()
            weekly = "week" in hint
            windows.append({"label": "Semana" if weekly else "5 horas", "weekly": weekly,
                            "remaining": round(remaining, 1), "resets_at": _epoch(bucket.get("reset_time"))})
        if windows:
            windows.sort(key=lambda w: w["weekly"])  # 5 hours first, like the Claude card
            name = group["name"]
            short = next((s for key, s in _SHORT if key in name.lower()), name)
            groups.append({"name": short, "windows": windows})
    return groups


class AntigravitySource:
    name = "antigravity"

    def __init__(self, exe: Optional[str] = None, refresh: float = REFRESH, timeout: float = 60,
                 run: Optional[Callable[[list[str]], str]] = None, background: bool = True) -> None:
        self.exe = exe if exe is not None else find_agy()
        self.refresh_every = refresh
        self.timeout = timeout
        self._run_command = run or self._subprocess
        self.background = background
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self.state = "loading"  # loading | ok | logged_out | error | stopped
        self.groups: list[Json] = []
        self.updated_at: Optional[float] = None  # last good reading
        self.checked_at: Optional[float] = None

    def _subprocess(self, command: list[str]) -> str:
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                timeout=self.timeout, creationflags=_NO_WINDOW)
        return result.stdout or result.stderr

    def refresh(self) -> None:
        """One `agy usage` run. Never raises."""
        if not self.exe or self.state == "stopped":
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
        usage = answer.get("usage") or {}
        if (answer.get("num_turns") or 0) > 0 or (usage.get("total_tokens") or 0) > 0:
            self._set("stopped", now)  # should never happen; if it does, never run it again
            return
        groups = parse_usage(answer) if answer.get("status") == "SUCCESS" else []
        if groups:
            with self._lock:
                self.state, self.groups, self.updated_at, self.checked_at = "ok", groups, now, now
        else:
            text = json.dumps(answer.get("response") or answer.get("error") or "")
            self._set("logged_out" if _LOGGED_OUT.search(text) else "error", now)

    def _set(self, state: str, now: float) -> None:
        with self._lock:  # keeps the last good groups: the card shows them with their time
            self.state, self.checked_at = state, now

    def _loop(self) -> None:
        while self.state != "stopped":
            self.refresh()
            time.sleep(self.refresh_every)

    def read(self) -> Json:
        if not self.exe:
            return {"installed": False}
        if self.background and self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="antigravity-usage", daemon=True)
            self._thread.start()
        with self._lock:
            lowest = min((w["remaining"] for g in self.groups for w in g["windows"]), default=None)
            return {
                "installed": True,
                "name": "Antigravity",
                "state": self.state,
                "groups": [{"name": g["name"], "windows": [dict(w) for w in g["windows"]]} for g in self.groups],
                "low": lowest is not None and lowest < LOW,
                "updated_at": self.updated_at,
                "checked_at": self.checked_at,
            }
