"""PC control from the phone (AJOLOCODE fork, 6.4): only these actions, nothing else.

- play_pause / next / previous: the media keys, so they work with any player.
- mute: the mute key (toggles: mutes, or turns the sound back on).
- lock: locks the PC (like Win+L).
- suspend: puts the PC to sleep.

No shutdown, restart or closing apps, on purpose. The page asks for a second tap before
sending any of them, and the server only accepts them from a paired device on the local
network (server.py). Windows only; elsewhere every action answers "not supported".
"""

from __future__ import annotations

import sys
import threading
import time
from typing import Any, Callable, Optional

ACTIONS = ("play_pause", "next", "previous", "mute", "lock", "suspend")
_KEYS = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "mute": 0xAD}  # VK_MEDIA_*, VK_VOLUME_MUTE
_KEYEVENTF_KEYUP = 0x0002


def _windll() -> Any:
    import ctypes
    return getattr(ctypes, "windll")  # Windows only; getattr keeps mypy happy on every OS


def _press(vk: int) -> None:
    user32 = _windll().user32
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, _KEYEVENTF_KEYUP, 0)


def _lock() -> None:
    _windll().user32.LockWorkStation()


def _suspend() -> None:
    time.sleep(1.5)  # let the answer reach the phone first
    # (hibernate=False, force=False, disable wake events=False). With hibernation turned on in
    # Windows, this call hibernates instead; Windows decides, not AjoloMonitor.
    _windll().powrprof.SetSuspendState(0, 0, 0)


def run(action: str, platform: str = sys.platform,
        do: Optional[Callable[[str], None]] = None) -> dict[str, object]:
    """Does `action`. `do` replaces the real system calls (tests)."""
    if action not in ACTIONS:
        return {"ok": False, "error": "unknown action"}
    if platform != "win32":
        return {"ok": False, "error": "not supported on this system"}
    if do is not None:
        do(action)
        return {"ok": True}
    try:
        if action in _KEYS:
            _press(_KEYS[action])
        elif action == "lock":
            _lock()
        else:  # suspend: after answering, or the phone never hears back
            threading.Thread(target=_suspend, name="pc-suspend", daemon=True).start()
    except (OSError, AttributeError) as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True}
