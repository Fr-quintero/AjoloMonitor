"""Spending per day and per week, in pesos (AJOLOCODE fork, 6.2).

Only real spending is counted:
- DeepSeek: what the balance goes DOWN between two readings (a top-up, the balance going up,
  is not spending). Kept per day in the balance's own currency and turned into MXN with a
  fixed rate: MXN_POR_USD in .env (17 by default) and config.CNY_PER_USD for yuan.
- Claude and Antigravity are subscriptions: using them costs nothing extra, so they are $0
  (the page says "suscripción"). No price is made up from tokens.

Saved in ~/.ajolomonitor/gasto.json (outside the repo), the last 35 days. Counting starts the
first time AjoloMonitor sees a balance: before that there is no data, so it shows $0.
Weeks start on Monday.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

from . import envfile
from .config import CNY_PER_USD
from .shapes import Json

LEDGER_FILE = Path.home() / ".ajolomonitor" / "gasto.json"
KEEP_DAYS = 35
MXN_PER_USD_DEFAULT = 17.0


def mxn_per_usd() -> float:
    try:
        rate = float(envfile.get("MXN_POR_USD") or MXN_PER_USD_DEFAULT)
    except ValueError:
        return MXN_PER_USD_DEFAULT
    return rate if rate > 0 else MXN_PER_USD_DEFAULT


def to_usd(amount: float, currency: str) -> Optional[float]:
    if currency == "USD":
        return amount
    if currency == "CNY":
        return amount / CNY_PER_USD
    return None


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())  # Monday


class Ledger:
    def __init__(self, path: Path = LEDGER_FILE) -> None:
        self.path = path
        self._lock = threading.Lock()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        self.data: Json = data if isinstance(data, dict) else {}

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(self.data, indent=1), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass  # spending is a nice-to-have: never break the balance reading over it

    def record_balance(self, tool: str, balance: float, currency: str, now: Optional[datetime] = None) -> None:
        """A new balance reading: a drop since the last one is spending of today."""
        now = now or datetime.now()
        with self._lock:
            entry = self.data.setdefault(tool, {})
            if not isinstance(entry.get("days"), dict):
                entry["days"] = {}
            last, last_currency = entry.get("last"), entry.get("currency")
            if isinstance(last, (int, float)) and last_currency == currency and balance < last:
                today = now.date().isoformat()
                entry["days"][today] = round(entry["days"].get(today, 0) + (last - balance), 6)
            if "since" not in entry:
                entry["since"] = now.date().isoformat()
            entry["last"], entry["currency"] = balance, currency
            oldest = (now.date() - timedelta(days=KEEP_DAYS)).isoformat()
            entry["days"] = {d: v for d, v in entry["days"].items() if d >= oldest}
            self._save()

    def summary(self, tool: str, today: Optional[date] = None) -> Json:
        """{"today": MXN, "week": MXN, "week_start": "YYYY-MM-DD", "since": first day counted or None}."""
        today = today or date.today()
        start = week_start(today)
        with self._lock:
            entry = self.data.get(tool) or {}
            raw_days = entry.get("days")
            days: Json = raw_days if isinstance(raw_days, dict) else {}
            currency = entry.get("currency") or "USD"
            since = entry.get("since")
        rate = mxn_per_usd()

        def mxn(total: float) -> Optional[float]:
            usd = to_usd(total, currency)
            return None if usd is None else round(usd * rate, 2)

        today_total = sum(v for d, v in days.items() if d == today.isoformat())
        week_total = sum(v for d, v in days.items() if start.isoformat() <= d <= today.isoformat())
        return {"today": mxn(today_total), "week": mxn(week_total), "week_start": start.isoformat(),
                "since": since, "rate": rate}
