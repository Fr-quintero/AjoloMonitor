"""Small pure functions: names, config validation, status line."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ajolomonitor import dev, statusline
from ajolomonitor.activity import friendly_name
from ajolomonitor.config import DEFAULTS, ConfigStore, clean
from ajolomonitor.hwinfo import short_cpu_name, short_gpu_name


class HardwareNamesTest(unittest.TestCase):
    def test_cpu_names(self):
        self.assertEqual(short_cpu_name("AMD Ryzen 5 7600X 6-Core Processor"), "Ryzen 5 7600X")
        self.assertEqual(short_cpu_name("13th Gen Intel(R) Core(TM) i7-13700K"), "Core i7-13700K")
        self.assertEqual(short_cpu_name("Intel(R) Core(TM) i5-8250U CPU @ 1.60GHz"), "Core i5-8250U")
        self.assertEqual(short_cpu_name("Apple M2 Pro"), "Apple M2 Pro")

    def test_gpu_names(self):
        self.assertEqual(short_gpu_name("NVIDIA GeForce RTX 4070"), "RTX 4070")
        self.assertEqual(short_gpu_name("AMD Radeon RX 7800 XT"), "Radeon RX 7800 XT")
        self.assertEqual(short_gpu_name("Intel(R) UHD Graphics 770"), "UHD Graphics 770")


class ConfigTest(unittest.TestCase):
    def test_clean_keeps_only_valid_values(self):
        self.assertEqual(clean({"theme": "ajolocode", "rotate": 30, "sound": False}),
                         {"theme": "ajolocode", "rotate": 30, "sound": False})
        # AJOLOCODE fork: the removed themes are no longer valid
        self.assertEqual(clean({"theme": "otro"}), {})
        self.assertEqual(clean({"theme": "grafite", "rotate": 7, "sound": "yes", "other": 1}), {})
        self.assertEqual(clean("not a dict"), {})

    def test_screens_keep_order_and_need_at_least_one(self):
        self.assertEqual(clean({"screens": ["pc", "hardware", "nope"]})["screens"], ["hardware", "pc"])
        self.assertNotIn("screens", clean({"screens": []}))
        # AJOLOCODE fork (Fase 3, 2026-12-15): the AI screen is gone; saved configs
        # naming it (or its old name "claude") load without a ghost screen.
        self.assertEqual(clean({"screens": ["claude", "ai", "pc"]})["screens"], ["pc"])
        # AJOLOCODE fork (audit 2026-12-11): Music, Photos and Game no longer exist.
        self.assertNotIn("screens", clean({"screens": ["music", "game", "photos", "ai", "claude"]}))

    def test_removed_settings_are_ignored(self):
        self.assertEqual(clean({"game_mode": False, "photo_seconds": 10, "update_check": True}), {})
        # Fase 3: the quota-spending limits check and its setting are gone.
        self.assertEqual(clean({"claude_limits": True}), {})

    def test_fan_names_and_cpu_fan(self):
        out = clean({"fan_names": {"Fan 2": "  Radiator  ", "Fan 3": "   "}, "cpu_fan": "Fan 2"})
        self.assertEqual(out["fan_names"], {"Fan 2": "Radiator"})  # empty name = back to original
        self.assertEqual(out["cpu_fan"], "Fan 2")
        self.assertIsNone(clean({"cpu_fan": None})["cpu_fan"])

    def test_new_screens_start_on_but_stay_off_once_turned_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps({"screens": ["hardware", "pc"]}), encoding="utf-8")  # an old file
            store = ConfigStore(path)
            # AJOLOCODE fork (7): the new default screens join; Hoy stays off.
            self.assertEqual(store.read()["screens"], ["hardware", "credits", "pc"])
            store.update({"screens": ["hardware", "pc"]})
            self.assertEqual(ConfigStore(path).read()["screens"], ["hardware", "pc"])

    def test_gpu_and_fans_cards_off_by_default(self):
        self.assertFalse(DEFAULTS["show_gpu"])
        self.assertFalse(DEFAULTS["show_fans"])
        self.assertEqual(clean({"show_gpu": True, "show_fans": "yes"}), {"show_gpu": True})

    def test_saved_config_with_only_removed_screens_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps({"screens": ["ai"], "screens_known": ["hardware", "ai", "pc"],
                                        "claude_limits": True}), encoding="utf-8")
            store = ConfigStore(path).read()
        self.assertEqual(store["screens"], ["hardware", "credits", "pc"])
        self.assertNotIn("claude_limits", store)

    def test_fork_defaults_three_screens_no_game_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            fresh = ConfigStore(Path(tmp) / "config.json").read()
        self.assertEqual(fresh["screens"], ["hardware", "credits", "pc"])
        self.assertNotIn("game_mode", fresh)

    def test_store_persists_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub" / "config.json"
            store = ConfigStore(path)
            self.assertEqual(store.read(), DEFAULTS)
            store.update({"sound": False, "rotate": 99})  # AJOLOCODE fork: one theme, so test another key
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["sound"], False)
            again = ConfigStore(path).read()
            self.assertEqual(again["sound"], False)
            self.assertEqual(again["rotate"], DEFAULTS["rotate"])  # invalid value ignored


class StatusLineTest(unittest.TestCase):
    def test_text(self):
        data = {"model": {"display_name": "Opus"}, "context_window": {"used_percentage": 12.4},
                "rate_limits": {"five_hour": {"used_percentage": 30}, "seven_day": {"used_percentage": 55.6}}}
        self.assertEqual(statusline.status_text(data), "Opus · ctx 12% · 5h 30% · week 56%")
        self.assertEqual(statusline.status_text({}), "Claude")

    def test_save_and_load_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(statusline, "LIMITS_FILE", Path(tmp) / "x" / "limits.json"):
                self.assertIsNone(statusline.load_limits())
                statusline.save_limits({"five_hour": {"used_percentage": 10, "resets_at": 1}})
                saved = statusline.load_limits()
        self.assertEqual(saved["rate_limits"]["five_hour"]["used_percentage"], 10)
        self.assertIn("updated_at", saved)


if __name__ == "__main__":
    unittest.main()


class CodeVersionTest(unittest.TestCase):
    """The page reloads when the "dev" field changes: on every agent start, and in dev
    mode also when a page file changes."""

    def test_changes_with_each_start_only(self):
        with mock.patch.object(dev.time, "time", return_value=1000.0):
            first = dev.DevSource(watch_web=False)
        with mock.patch.object(dev.time, "time", return_value=1000.5):
            second = dev.DevSource(watch_web=False)
        self.assertEqual(first.read(), first.read())
        self.assertNotEqual(first.read(), second.read())  # a restart, even within the same second
        self.assertNotIn("-", first.read())  # page files aren't watched outside dev mode
        self.assertIn("-", dev.DevSource().read())
