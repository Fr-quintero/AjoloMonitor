"""Claude limits from `claude -p "/usage"` (AJOLOCODE fork). No Claude Code needed: fake runs."""

from __future__ import annotations

import json
import unittest
from datetime import datetime
from unittest import mock

from ajolomonitor import claude_usage
from ajolomonitor.claude_usage import COMMAND, GUARD_MODEL, UsageReader, parse_usage, reset_epoch

NOW = datetime(2026, 12, 9, 12, 0)
REAL_TEXT = (  # Claude Code 2.1.336's answer on the developer's PC (Dec 9, 2026)
    "You are currently using your subscription to power your Claude Code usage\n\n"
    "Current session: 45% used · resets Dec 9, 3:30pm (America/Mexico_City)\n"
    "Current week (all models): 36% used · resets Dec 15, 3am (America/Mexico_City)\n\n"
    "What's contributing to your usage?\n"
)


def answer(text=REAL_TEXT, **extra):
    data = {"type": "result", "is_error": False, "total_cost_usd": 0, "num_turns": 0, "modelUsage": {},
            "usage": {"input_tokens": 0, "output_tokens": 0}, "result": text}
    data.update(extra)
    return json.dumps(data)


class ParseTest(unittest.TestCase):
    def test_real_answer(self):
        limits = parse_usage(REAL_TEXT, NOW)
        self.assertEqual(set(limits), {"five_hour", "seven_day"})
        self.assertEqual(limits["five_hour"]["used_percentage"], 45.0)
        self.assertEqual(limits["five_hour"]["resets_at"], datetime(2026, 12, 9, 15, 30).timestamp())
        self.assertEqual(limits["seven_day"]["used_percentage"], 36.0)
        self.assertEqual(limits["seven_day"]["resets_at"], datetime(2026, 12, 15, 3, 0).timestamp())

    def test_newer_answer_with_progress(self):
        # Claude Code 2.1.336 on Dec 11, 2026: progress between "used" and "resets"
        text = ("Current session: 16% used · 2h 42m of 5h · resets Dec 11, 3pm (America/Mexico_City)\n"
                "Current week (all models): 81% used · day 4 of 7 · resets Dec 15, 3am (America/Mexico_City)\n")
        limits = parse_usage(text, datetime(2026, 12, 11, 12, 40))
        self.assertEqual(limits["five_hour"]["used_percentage"], 16.0)
        self.assertEqual(limits["five_hour"]["resets_at"], datetime(2026, 12, 11, 15, 0).timestamp())
        self.assertEqual(limits["seven_day"]["used_percentage"], 81.0)
        self.assertEqual(limits["seven_day"]["resets_at"], datetime(2026, 12, 15, 3, 0).timestamp())

    def test_per_model_week(self):
        limits = parse_usage("Current week (Opus): 12.5% used · resets in 2d 4h\n", NOW)
        self.assertEqual(limits["seven_day_opus"]["used_percentage"], 12.5)

    def test_reset_formats(self):
        self.assertEqual(reset_epoch("3:30pm", NOW), datetime(2026, 12, 9, 15, 30).timestamp())
        self.assertEqual(reset_epoch("9am", NOW), datetime(2026, 12, 10, 9, 0).timestamp())  # past: tomorrow
        self.assertEqual(reset_epoch("12am", NOW), datetime(2026, 12, 10, 0, 0).timestamp())
        self.assertEqual(reset_epoch("Jan 2, 1pm", NOW), datetime(2027, 1, 2, 13, 0).timestamp())  # next year
        self.assertEqual(reset_epoch("in 1d 2h 5m", NOW), datetime(2026, 12, 10, 14, 5).timestamp())
        for bad in ("soon", "Foo 3, 1pm", "Feb 30, 1pm", ""):
            self.assertIsNone(reset_epoch(bad, NOW), bad)

    def test_nothing_to_read(self):
        self.assertEqual(parse_usage("Please run /login", NOW), {})


class ReaderTest(unittest.TestCase):
    def reader(self, output):
        self.saved = []
        run = mock.Mock(side_effect=output if isinstance(output, Exception) else None, return_value=output)
        return UsageReader(exe="claude", run=run, save=self.saved.append), run

    def test_command_can_never_call_a_model(self):
        self.assertIn("/usage", COMMAND)
        self.assertEqual(COMMAND[COMMAND.index("--model") + 1], GUARD_MODEL)
        self.assertIn("--no-session-persistence", COMMAND)
        self.assertIn("--strict-mcp-config", COMMAND)

    def test_ok_saves_the_limits(self):
        reader, run = self.reader(answer())
        reader.check()
        self.assertEqual(run.call_args[0][0][0], "claude")
        self.assertEqual(reader.state, "ok")
        self.assertEqual(self.saved[0]["five_hour"]["used_percentage"], 45.0)

    def test_any_spending_stops_it_for_good(self):
        for spent in ({"total_cost_usd": 0.001}, {"num_turns": 1}, {"modelUsage": {"x": {}}},
                      {"usage": {"output_tokens": 3}}):
            reader, run = self.reader(answer(**spent))
            reader.check()
            self.assertEqual(reader.state, "stopped", spent)
            self.assertEqual(self.saved, [])
            reader.check()
            run.assert_called_once()  # never runs again

    def test_logged_out(self):
        reader, _ = self.reader(answer("Not logged in · Please run /login", is_error=True))
        reader.check()
        self.assertEqual(reader.state, "logged_out")
        self.assertEqual(self.saved, [])

    def test_failures_never_raise(self):
        for output in (OSError("missing"), "not json", "[]"):
            reader, _ = self.reader(output)
            reader.check()
            self.assertEqual(reader.state, "error")

    def test_without_claude_nothing_runs(self):
        with mock.patch.object(claude_usage, "find_claude", return_value=None):
            reader = UsageReader()
        self.assertFalse(reader.available)
        reader.start()
        reader.check()
        self.assertEqual(reader.state, "waiting")


if __name__ == "__main__":
    unittest.main()
