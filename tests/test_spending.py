"""Spending in pesos (AJOLOCODE fork, 6.2): only balance drops count, per day and week."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

from ajolomonitor import spending
from ajolomonitor.spending import Ledger


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "gasto.json"
        patcher = mock.patch.object(spending, "mxn_per_usd", return_value=20.0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def test_drops_are_spending_top_ups_are_not(self):
        led = Ledger(self.path)
        led.record_balance("deepseek", 10.0, "USD", datetime(2026, 12, 7, 9))   # Monday, first seen
        led.record_balance("deepseek", 9.5, "USD", datetime(2026, 12, 7, 10))   # spent 0.5
        led.record_balance("deepseek", 20.0, "USD", datetime(2026, 12, 8, 9))   # top-up
        led.record_balance("deepseek", 19.0, "USD", datetime(2026, 12, 9, 9))   # spent 1.0
        s = led.summary("deepseek", date(2026, 12, 9))
        self.assertEqual(s["today"], 20.0)   # 1 USD * 20
        self.assertEqual(s["week"], 30.0)    # 1.5 USD * 20
        self.assertEqual(s["week_start"], "2026-12-07")
        self.assertEqual(s["since"], "2026-12-07")

    def test_last_week_is_not_this_week(self):
        led = Ledger(self.path)
        led.record_balance("deepseek", 10.0, "USD", datetime(2026, 12, 5, 9))   # Saturday
        led.record_balance("deepseek", 8.0, "USD", datetime(2026, 12, 6, 9))    # Sunday: 2
        s = led.summary("deepseek", date(2026, 12, 7))                          # next Monday
        self.assertEqual((s["today"], s["week"]), (0.0, 0.0))

    def test_survives_a_restart_and_a_broken_file(self):
        Ledger(self.path).record_balance("deepseek", 5.0, "USD", datetime(2026, 12, 9, 9))
        led = Ledger(self.path)
        led.record_balance("deepseek", 4.0, "USD", datetime(2026, 12, 9, 10))
        self.assertEqual(led.summary("deepseek", date(2026, 12, 9))["today"], 20.0)
        self.path.write_text("{not json", encoding="utf-8")
        self.assertEqual(Ledger(self.path).summary("deepseek", date(2026, 12, 9))["today"], 0.0)

    def test_yuan_is_converted(self):
        led = Ledger(self.path)
        led.record_balance("deepseek", 72.0, "CNY", datetime(2026, 12, 9, 9))
        led.record_balance("deepseek", 64.8, "CNY", datetime(2026, 12, 9, 10))  # 7.2 CNY = 1 USD
        self.assertEqual(led.summary("deepseek", date(2026, 12, 9))["today"], 20.0)


if __name__ == "__main__":
    unittest.main()
