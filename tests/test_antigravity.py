"""Antigravity quota from `agy usage --json` (AJOLOCODE fork). No Antigravity needed: fake runs."""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone
from unittest import mock

from ajolomonitor import antigravity
from ajolomonitor.antigravity import COMMAND, AntigravitySource, parse_usage

# agy 1.5.24's answer on the developer's PC (Dec 9, 2026), descriptions trimmed.
REAL = {
    "conversation_id": "", "status": "SUCCESS", "duration_seconds": 0, "num_turns": 0,
    "usage": {"input_tokens": 0, "output_tokens": 0, "thinking_tokens": 0, "cache_read_tokens": 0, "total_tokens": 0},
    "command": {"name": "usage", "data": {"groups": [
        {"name": "Gemini Models", "buckets": [
            {"id": "gemini-weekly", "name": "Weekly Limit Remaining", "window": "weekly",
             "remaining_fraction": 0.9475252628326416, "reset_time": "2026-12-14T23:27:29Z"},
            {"id": "gemini-5h", "name": "Five Hour Limit Remaining", "window": "5h",
             "remaining_fraction": 1, "reset_time": "2026-12-09T23:26:29Z"}]},
        {"name": "Claude and GPT models", "buckets": [
            {"id": "3p-weekly", "name": "Weekly Limit Remaining", "window": "weekly",
             "remaining_fraction": 1, "reset_time": "1970-01-01T00:00:00Z"},
            {"id": "3p-5h", "name": "Five Hour Limit Remaining", "window": "5h",
             "remaining_fraction": 1, "reset_time": "1970-01-01T00:00:00Z"}]}]}},
}


def with_fraction(fraction):
    data = json.loads(json.dumps(REAL))
    data["command"]["data"]["groups"][0]["buckets"][0]["remaining_fraction"] = fraction
    return data


class ParseTest(unittest.TestCase):
    def test_real_answer(self):
        gemini, others = parse_usage(REAL)
        self.assertEqual(gemini["name"], "Gemini")
        self.assertEqual([w["label"] for w in gemini["windows"]], ["5 horas", "Semana"])
        week = gemini["windows"][1]
        self.assertEqual(week["remaining"], 94.8)
        self.assertEqual(week["resets_at"], datetime(2026, 12, 14, 23, 27, 29, tzinfo=timezone.utc).timestamp())
        self.assertEqual(others["name"], "Claude / GPT")
        self.assertIsNone(others["windows"][0]["resets_at"])  # 1970: window not started

    def test_malformed_groups_are_skipped(self):
        bad = {"command": {"data": {"groups": ["x", {"name": 3}, {"name": "Gemini", "buckets": [{"window": "5h"}]}]}}}
        self.assertEqual(parse_usage(bad), [])
        self.assertEqual(parse_usage({}), [])


class SourceTest(unittest.TestCase):
    def source(self, output):
        run = mock.Mock(side_effect=output if isinstance(output, Exception) else None, return_value=output)
        return AntigravitySource(exe="agy", run=run, background=False), run

    def test_ok(self):
        src, run = self.source(json.dumps(REAL))
        src.refresh()
        self.assertEqual(run.call_args[0][0], ["agy", *COMMAND])
        out = src.read()
        self.assertEqual(out["state"], "ok")
        self.assertEqual(len(out["groups"]), 2)
        self.assertFalse(out["low"])
        self.assertIsNotNone(out["updated_at"])

    def test_low(self):
        src, _ = self.source(json.dumps(with_fraction(0.1)))
        src.refresh()
        self.assertTrue(src.read()["low"])

    def test_spending_stops_it_for_good(self):
        for extra in ({"num_turns": 1}, {"usage": {"total_tokens": 5}}):
            data = dict(REAL, **extra)
            src, run = self.source(json.dumps(data))
            src.refresh()
            src.refresh()
            self.assertEqual(src.read()["state"], "stopped")
            self.assertEqual(src.read()["groups"], [])
            run.assert_called_once()

    def test_logged_out_and_errors_keep_the_last_reading(self):
        src, run = self.source(json.dumps(REAL))
        src.refresh()
        first = src.read()["updated_at"]
        run.return_value = "Please sign in to Antigravity"
        src.refresh()
        out = src.read()
        self.assertEqual(out["state"], "logged_out")
        self.assertEqual(out["updated_at"], first)
        self.assertEqual(len(out["groups"]), 2)
        for output in (OSError("gone"), "garbage", json.dumps({"status": "ERROR"})):
            src, _ = self.source(output)
            src.refresh()
            self.assertEqual(src.read()["state"], "error")

    def test_without_the_cli_no_card(self):
        with mock.patch.object(antigravity, "find_agy", return_value=None):
            self.assertEqual(AntigravitySource().read(), {"installed": False})


if __name__ == "__main__":
    unittest.main()
