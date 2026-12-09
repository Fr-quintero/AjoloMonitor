"""DeepSeek API balance (AJOLOCODE fork).

Read-only: one GET to https://api.deepseek.com/user/balance, which uses no tokens and
changes nothing. It runs in its own thread at most once a minute; read() only returns the
last result, so the sampler's one-second loop never waits on the network.

- No DEEPSEEK_API_KEY (environment or .env, see envfile.py): state "no_key" ("Sin configurar").
- No network / timeout: state "offline" ("Sin conexión"), keeping the last balance and the
  time it was read.
- The key rejected (401): "bad_key". Anything else unexpected: "error". Never crashes.

Response (https://api-docs.deepseek.com/api/get-user-balance):
    {"is_available": true,
     "balance_infos": [{"currency": "CNY", "total_balance": "110.00",
                        "granted_balance": "10.00", "topped_up_balance": "100.00"}]}
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from typing import Callable, Optional

from . import __version__, envfile
from .config import ALERT_DEEPSEEK_USD, CNY_PER_USD
from .spending import Ledger
from .shapes import Json
from .update import ssl_context

URL = "https://api.deepseek.com/user/balance"
KEY_NAME = "DEEPSEEK_API_KEY"
REFRESH = 60  # seconds between requests (the fork's rule: balances at most once a minute)
# Below this the card turns red: ALERT_DEEPSEEK_USD (config.py), and about the same in yuan
# (a fixed approximation, CNY_PER_USD, not a live exchange rate).
LOW = {"USD": ALERT_DEEPSEEK_USD, "CNY": round(ALERT_DEEPSEEK_USD * CNY_PER_USD, 2)}

Fetch = Callable[[str, str], bytes]  # (url, key) -> response body; raises on failure


def _fetch(url: str, key: str) -> bytes:
    request = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "User-Agent": f"AjoloMonitor/{__version__}",
    })
    with urllib.request.urlopen(request, timeout=15, context=ssl_context()) as resp:
        data: bytes = resp.read()
        return data


def _amount(value: object) -> Optional[float]:
    try:
        return round(float(value), 2)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def parse_balance(body: bytes) -> tuple[Optional[bool], list[Json]]:
    """(is_available, [{currency, total, granted, topped_up}]); malformed entries are skipped."""
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("unexpected response")
    balances: list[Json] = []
    for info in data.get("balance_infos") or []:
        if not isinstance(info, dict) or not isinstance(info.get("currency"), str):
            continue
        total = _amount(info.get("total_balance"))
        if total is None:
            continue
        balances.append({
            "currency": info["currency"].upper(),
            "total": total,
            "granted": _amount(info.get("granted_balance")),
            "topped_up": _amount(info.get("topped_up_balance")),
        })
    available = data.get("is_available")
    return (available if isinstance(available, bool) else None), balances


def is_low(balances: list[Json], available: Optional[bool]) -> bool:
    if available is False:  # DeepSeek itself says the balance can't pay for calls
        return True
    return any(b["currency"] in LOW and b["total"] < LOW[b["currency"]] for b in balances)


class DeepSeekSource:
    name = "deepseek"

    def __init__(self, fetch: Fetch = _fetch, key: Callable[[], Optional[str]] = lambda: envfile.get(KEY_NAME),
                 refresh: float = REFRESH, background: bool = True,
                 ledger: Optional[Ledger] = None) -> None:
        """`background=False` (tests): no thread; call refresh() by hand. `ledger` (6.2) keeps
        the spending per day; None (tests) keeps nothing."""
        self.fetch = fetch
        self.ledger = ledger
        self.key = key
        self.refresh_every = refresh
        self.background = background
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self.state = "loading"
        self.message: Optional[str] = None
        self.balances: list[Json] = []
        self.available: Optional[bool] = None
        self.updated_at: Optional[float] = None  # last successful reading
        self.checked_at: Optional[float] = None  # last attempt, successful or not

    def refresh(self) -> None:
        """One request (or none, without a key). Never raises."""
        key = self.key()
        now = time.time()
        if not key:
            with self._lock:
                self.state, self.message, self.checked_at = "no_key", None, now
                self.balances, self.available, self.updated_at = [], None, None
            return
        try:
            available, balances = parse_balance(self.fetch(URL, key))
        except urllib.error.HTTPError as e:
            state, message = ("bad_key", None) if e.code in (401, 403) else ("error", f"HTTP {e.code}")
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            state, message = "offline", None
        except (ValueError, KeyError, TypeError):
            state, message = "error", "respuesta inesperada"
        else:
            with self._lock:
                self.state, self.message, self.checked_at = "ok", None, now
                self.balances, self.available, self.updated_at = balances, available, now
            if self.ledger is not None and balances:
                self.ledger.record_balance("deepseek", balances[0]["total"], balances[0]["currency"])
            return
        with self._lock:  # keep the last good balance: the card shows it with its time
            self.state, self.message, self.checked_at = state, message, now

    def _loop(self) -> None:
        while True:
            self.refresh()
            time.sleep(self.refresh_every)

    def read(self) -> Json:
        if self.background and self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="deepseek-balance", daemon=True)
            self._thread.start()
        with self._lock:
            return {
                "installed": True,
                "name": "DeepSeek",
                "state": self.state,
                "message": self.message,
                "available": self.available,
                "balances": [dict(b) for b in self.balances],
                "low": is_low(self.balances, self.available) if self.balances else False,
                "updated_at": self.updated_at,
                "checked_at": self.checked_at,
                # AJOLOCODE fork (6.2): spent today / this week, in MXN (spending.py)
                "spending": self.ledger.summary("deepseek") if self.ledger is not None else None,
            }
