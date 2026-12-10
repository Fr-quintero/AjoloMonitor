"""The CPU's current clock and the laptop's battery (AJOLOCODE fork, Hardware annex).

Clock: LibreHardwareMonitor gives it when the CPU exposes it; many laptops don't (this
Core Ultra 5 doesn't). Then Windows' own counters do, the way Task Manager computes its
"Speed": base frequency x "% Processor Performance" (it goes past 100 % in turbo). The
counters are added by their English names, so it works on a Spanish Windows too.
Elsewhere: psutil's reading. Anything that fails gives None (the row just isn't shown).

Battery: what Windows itself reports (GetSystemPowerStatus), which tells "charging" apart
from "plugged in but not charging" (a charge limit such as 80 % holds it there). The time
left is only passed on when Windows gives one; it's never estimated here.
"""

from __future__ import annotations

import sys
from typing import Any, Optional

import psutil

from .shapes import Json

_PERF = r"\Processor Information(_Total)\% Processor Performance"
_BASE = r"\Processor Information(_Total)\Processor Frequency"
_DOUBLE = 0x00000200  # PDH_FMT_DOUBLE


class CpuClock:
    """Current average clock in MHz, or None."""

    def __init__(self) -> None:
        self._query: Any = None
        self._counters: list[Any] = []
        self._broken = sys.platform != "win32"

    def _open(self) -> bool:
        import ctypes

        pdh = ctypes.WinDLL("pdh")  # type: ignore[attr-defined,unused-ignore]
        query = ctypes.c_void_p()
        if pdh.PdhOpenQueryW(None, None, ctypes.byref(query)) != 0:
            return False
        counters = []
        for path in (_PERF, _BASE):
            counter = ctypes.c_void_p()
            if pdh.PdhAddEnglishCounterW(query, path, None, ctypes.byref(counter)) != 0:
                pdh.PdhCloseQuery(query)
                return False
            counters.append(counter)
        pdh.PdhCollectQueryData(query)  # the first sample only sets the starting point
        self._pdh, self._query, self._counters = pdh, query, counters
        return True

    def read(self) -> Optional[float]:
        if self._broken:
            return self._psutil()
        try:
            if self._query is None and not self._open():
                self._broken = True
                return None
            import ctypes

            class Value(ctypes.Structure):
                _fields_ = [("status", ctypes.c_ulong), ("pad", ctypes.c_ulong), ("value", ctypes.c_double)]

            if self._pdh.PdhCollectQueryData(self._query) != 0:
                return None
            got = []
            for counter in self._counters:
                v = Value()
                if self._pdh.PdhGetFormattedCounterValue(counter, _DOUBLE, None, ctypes.byref(v)) != 0:
                    return None
                got.append(v.value)
            perf, base = got
            if base <= 0 or perf <= 0:
                return None
            return float(round(base * perf / 100.0))
        except (OSError, AttributeError, ValueError):
            self._broken = True
            return None

    @staticmethod
    def _psutil() -> Optional[float]:
        if sys.platform == "win32":
            return None  # psutil only knows the base clock here: it would always say the same
        try:
            freq = psutil.cpu_freq()
        except (OSError, NotImplementedError, AttributeError):
            return None
        return round(freq.current, 0) if freq and freq.current > 0 else None


def parse_power_status(ac_line: int, flag: int, percent: int, seconds: int) -> Optional[Json]:
    """Windows' SYSTEM_POWER_STATUS fields -> what the page shows, or None without a battery."""
    if flag == 128 or flag == 255 or percent == 255:  # no battery / unknown
        return None
    return {
        "percent": percent,
        "plugged": ac_line == 1,
        "charging": bool(flag & 8),
        # 0xFFFFFFFF = Windows doesn't know (always so while plugged in)
        "secsleft": seconds if 0 < seconds < 0xFFFFFFFF else None,
    }


def laptop_battery() -> Optional[Json]:
    if sys.platform == "win32":
        try:
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
                            ("saver", ctypes.c_ubyte), ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]

            st = Status()
            if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):  # type: ignore[attr-defined,unused-ignore]
                return None
            return parse_power_status(st.ac, st.flag, st.percent, st.life)
        except (OSError, AttributeError):
            return None
    try:
        b = psutil.sensors_battery()
    except (OSError, NotImplementedError, AttributeError):
        return None
    if b is None:
        return None
    secs = b.secsleft if isinstance(b.secsleft, int) and b.secsleft > 0 else None
    return {"percent": round(b.percent), "plugged": bool(b.power_plugged),
            "charging": bool(b.power_plugged) and b.percent < 100, "secsleft": secs}
