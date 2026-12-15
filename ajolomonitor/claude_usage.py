"""Claude subscription limits read with `claude -p "/usage"` (AJOLOCODE fork).

`/usage` is a local Claude Code command: it shows the 5-hour and weekly windows of the
account signed in on this PC and makes no model call (checked: cost 0, 0 tokens, 0 turns).
That's how this fork gets the limits for people who don't use the terminal (Claude only
through Hermes or another app), without spending any quota.

Safety, so it can never spend: the command always gets a model that doesn't exist, so if a
future Claude Code sent "/usage" to a model instead, the call would fail rather than use
tokens. If an answer ever reports a cost, tokens or turns anyway, this reader turns itself
off until AjoloMonitor restarts. It runs in its own thread, in PROBE_DIR (so ClaudeSource
hides its session), with no MCP servers or hooks, every REFRESH seconds.

The windows are saved in the file the status line writes (statusline.save_limits), so the
existing Claude card shows them unchanged.

Output lines it reads (Claude Code 2.1; newer ones add "· 2h 42m of 5h ·" before "resets"):
    Current session: 45% used · resets Dec 9, 3:30pm (America/Mexico_City)
    Current week (all models): 36% used · resets Dec 15, 3am (America/Mexico_City)
    Current week (Opus): 12% used · resets in 2d 4h
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

from .shapes import Json
from .statusline import save_limits

REFRESH = 120  # seconds; each run takes ~4 s of a Claude Code process
PROBE_DIR = Path.home() / ".ajolomonitor" / "probe"  # working folder, so its session is easy to hide
GUARD_MODEL = "ajolomonitor-no-model"  # doesn't exist: a model call would fail, not spend
COMMAND = [
    "-p", "/usage", "--output-format", "json", "--no-session-persistence",
    "--model", GUARD_MODEL, "--strict-mcp-config", "--settings", '{"disableAllHooks":true}',
]
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Claude Code 2.1.3xx adds progress between "used" and "resets" ("· 2h 42m of 5h ·", "· day 4 of 7 ·"):
# anything on the same line is skipped.
_WINDOW = re.compile(r"Current (session|week) *(?:\(([^)]+)\))?:\s*([0-9.]+)%\s*used[^\r\n]*?\bresets\s+([^(\r\n]+)")
_LOGGED_OUT = re.compile(r"not logged in|please run /login|/login|invalid api key|oauth token", re.I)
# "Dec 9, 3:30pm", "Dec 15, 3am", "3:30pm": parsed by hand, not strptime, whose month and
# am/pm names follow the PC's language.
_WHEN = re.compile(r"^(?:([A-Za-z]{3})[A-Za-z]*\.?\s+(\d{1,2}),?\s+)?(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\.?$", re.I)
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def find_claude() -> Optional[str]:
    found = shutil.which("claude")
    if found:
        return found
    local = Path.home() / ".local" / "bin" / "claude.exe"  # the native installer's place on Windows
    return str(local) if local.is_file() else None


def reset_epoch(text: str, now: Optional[datetime] = None) -> Optional[float]:
    """'Dec 9, 3:30pm' / '3am' / 'in 2d 4h 5m' -> epoch, in this PC's time zone (the one
    Claude Code prints). A date already past means next year; a bare time, tomorrow."""
    now = now or datetime.now()
    text = text.strip().rstrip("·").strip()
    if text.startswith("in "):
        parts = dict((unit, int(n)) for n, unit in re.findall(r"(\d+)\s*([dhm])", text))
        if not parts:
            return None
        return (now + timedelta(days=parts.get("d", 0), hours=parts.get("h", 0), minutes=parts.get("m", 0))).timestamp()
    clock = _WHEN.match(text)
    if not clock:
        return None
    month_name, day, hour_text, minute, half = clock.groups()
    hour = int(hour_text) % 12 + (12 if half.lower() == "p" else 0)
    try:
        at = now.replace(hour=hour, minute=int(minute or 0), second=0, microsecond=0)
        if month_name:
            if month_name.lower() not in _MONTHS:
                return None
            at = at.replace(month=_MONTHS.index(month_name.lower()) + 1, day=int(day))
            if at < now - timedelta(hours=1):
                at = at.replace(year=now.year + 1)
        elif at < now - timedelta(hours=1):
            at += timedelta(days=1)
    except ValueError:  # "Feb 30" and the like
        return None
    return at.timestamp()


def parse_usage(text: str, now: Optional[datetime] = None) -> Json:
    """The /usage text -> the status line's rate_limits shape:
    {"five_hour": {"used_percentage": 45.0, "resets_at": ...}, "seven_day": {...}, "seven_day_opus": {...}}."""
    limits: Json = {}
    for kind, scope, pct, reset in _WINDOW.findall(text):
        scope = scope.strip()
        if kind == "session":
            key = "five_hour"
        elif not scope or scope.lower() == "all models":
            key = "seven_day"
        else:
            key = "seven_day_" + re.sub(r"[^a-z0-9]+", "_", scope.lower()).strip("_")
        limits[key] = {"used_percentage": float(pct), "resets_at": reset_epoch(reset, now)}
    return limits


class UsageReader:
    """Runs /usage in the background; `state` says how the last run went."""

    def __init__(self, exe: Optional[str] = None, refresh: float = REFRESH, timeout: float = 60,
                 run: Optional[Callable[[list[str]], str]] = None,
                 save: Callable[[Json], None] = save_limits) -> None:
        self.exe = exe if exe is not None else find_claude()
        self.refresh_every = refresh
        self.timeout = timeout
        self._run_command = run or self._subprocess
        self.save = save
        self.state = "waiting"  # waiting | ok | logged_out | no_data | error | stopped
        self.checked_at: Optional[float] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def available(self) -> bool:
        return bool(self.exe)

    def start(self) -> None:
        if self.exe and self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="claude-usage", daemon=True)
            self._thread.start()

    def _loop(self) -> None:
        while self.state != "stopped":
            self.check()
            time.sleep(self.refresh_every)

    def _subprocess(self, command: list[str]) -> str:
        PROBE_DIR.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(command, cwd=PROBE_DIR, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=self.timeout, creationflags=_NO_WINDOW)
        return result.stdout

    def check(self) -> None:
        """One /usage run. Never raises."""
        if not self.exe or self.state == "stopped":
            return
        self.checked_at = time.time()
        try:
            answer = json.loads(self._run_command([self.exe, *COMMAND]))
        except (OSError, subprocess.SubprocessError, ValueError):
            self.state = "error"
            return
        if not isinstance(answer, dict):
            self.state = "error"
            return
        usage = answer.get("usage") or {}
        spent = (answer.get("total_cost_usd") or 0) > 0 or (answer.get("num_turns") or 0) > 0 \
            or bool(answer.get("modelUsage")) or (usage.get("output_tokens") or 0) > 0
        if spent:  # should never happen; if it does, never run it again
            self.state = "stopped"
            return
        result = answer.get("result")
        text = result if isinstance(result, str) else ""
        limits = parse_usage(text)
        if limits:
            self.save(limits)
            self.state = "ok"
        elif answer.get("is_error") or _LOGGED_OUT.search(text):
            self.state = "logged_out"
        else:
            self.state = "no_data"
