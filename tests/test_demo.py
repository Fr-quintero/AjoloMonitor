"""Demo data must keep the same shape as the real sources, or the page breaks in --demo."""

import os
import tempfile
import unittest
from unittest import mock

from ajolomonitor import claude
from ajolomonitor.activity import ActivitySource
from ajolomonitor.demo import DemoActivity, DemoClaude, DemoSystem
from ajolomonitor.sources import SystemSource


class DemoShapeTest(unittest.TestCase):
    def test_system(self):
        with mock.patch("ajolomonitor.sources.ram_name", return_value="16 GB"):
            real = SystemSource()
        real.sensors.nvidia.exe = None  # keep the test independent of the machine's GPU
        real_data, demo = real.read(), DemoSystem().read()
        self.assertEqual(set(demo), set(real_data))
        for key in ("cpu", "ram", "net"):
            self.assertEqual(set(demo[key]), set(real_data[key]), key)

    def test_ai_tools(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.object(claude, "load_limits", return_value=None):
            os.mkdir(os.path.join(home, "sessions"))
            chats = os.path.join(home, "tmp", "project", "chats")
            os.makedirs(chats)
            with open(os.path.join(chats, "session-1.jsonl"), "w", encoding="utf-8") as f:
                f.write('{"sessionId": "s1"}\n')
            real = claude.ClaudeSource(home=home).read()
        demo = DemoClaude().read()
        self.assertEqual(set(demo), set(real))
        self.assertEqual(set(demo["today"]), set(real["today"]))

    def test_activity(self):
        self.assertEqual(set(DemoActivity().read()), set(ActivitySource().read()))


if __name__ == "__main__":
    unittest.main()
