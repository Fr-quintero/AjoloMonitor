"""Muse Code allowance from `muse usage --json` (AJOLOCODE fork). No Muse needed: fake runs."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ajolomonitor.muse import COMMAND, MuseSource, find_muse, parse_usage

# muse 1.4.28's answer on the developer's PC (Dec 17, 2026).
REAL = {"allowance": {"asOfMs": 1797528380284, "source": "mint", "tier": "Muse Code Everyday Usage",
                      "weekly": {"resetsAtMs": 1797811200000, "usedPercent": 94},
                      "window": {"resetsAtMs": 1797543822000, "usedPercent": 56}},
        "hint": None, "reason": None, "schemaVersion": 1}


def source(answer, exe="muse-bin.exe"):
    calls = []

    def run(command):
        calls.append(command)
        return answer if isinstance(answer, str) else json.dumps(answer)

    return MuseSource(exe=exe, run=run, background=False), calls


class ParseTest(unittest.TestCase):
    def test_real_answer(self):
        parsed = parse_usage(REAL)
        assert parsed is not None
        self.assertEqual(parsed["plan"], "Everyday Usage")
        five, week = parsed["windows"]
        self.assertEqual((five["label"], five["weekly"], five["remaining"]), ("5 horas", False, 44.0))
        self.assertEqual((week["label"], week["weekly"], week["remaining"]), ("Semana", True, 6.0))
        self.assertEqual(week["resets_at"], 1797811200.0)

    def test_no_allowance(self):
        self.assertIsNone(parse_usage({"allowance": None, "reason": "not signed in"}))


class SourceTest(unittest.TestCase):
    def test_reads_and_flags_low(self):
        src, calls = source(REAL)
        src.refresh()
        self.assertEqual(calls, [["muse-bin.exe", *COMMAND]])
        data = src.read()
        self.assertEqual(data["state"], "ok")
        self.assertTrue(data["low"])  # 6 % left of the week
        self.assertEqual(len(data["windows"]), 2)

    def test_logged_out(self):
        src, _ = source({"allowance": None, "reason": "Not signed in. Run muse to log in."})
        src.refresh()
        self.assertEqual(src.read()["state"], "logged_out")

    def test_garbage_is_error_and_keeps_last_good(self):
        src, _ = source(REAL)
        src.refresh()
        src._run_command = lambda command: "boom"
        src.refresh()
        data = src.read()
        self.assertEqual(data["state"], "error")
        self.assertEqual(len(data["windows"]), 2)

    def test_stops_if_it_ever_spends(self):
        answer = dict(REAL, usage={"total_tokens": 12})
        src, calls = source(answer)
        src.refresh()
        src.refresh()
        self.assertEqual(src.read()["state"], "stopped")
        self.assertEqual(len(calls), 1)

    def test_not_installed(self):
        src = MuseSource(find=lambda: None, background=False)
        self.assertEqual(src.read(), {"installed": False})


class FindTest(unittest.TestCase):
    def test_uses_installed_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / ".muse-version").write_text("1.4.28-R1\n", encoding="utf-8")
            (folder / "muse-bin-1.4.28-R1.exe").write_bytes(b"")
            (folder / "muse-bin-1.4.0.exe").write_bytes(b"")
            self.assertEqual(find_muse(folder), str(folder / "muse-bin-1.4.28-R1.exe"))


if __name__ == "__main__":
    unittest.main()
