import unittest

from ajolomonitor import history
from ajolomonitor.cpuclock import CpuClock, parse_power_status


class PowerStatusTest(unittest.TestCase):
    def test_plugged_in_and_held_by_a_charge_limit_is_not_charging(self):
        self.assertEqual(parse_power_status(1, 1, 80, 0xFFFFFFFF),
                         {"percent": 80, "plugged": True, "charging": False, "secsleft": None})

    def test_charging(self):
        self.assertTrue(parse_power_status(1, 8 | 1, 55, 0xFFFFFFFF)["charging"])

    def test_on_battery_with_the_time_windows_gives(self):
        b = parse_power_status(0, 1, 64, 7200)
        self.assertEqual((b["plugged"], b["secsleft"]), (False, 7200))

    def test_no_battery_or_unknown_is_none(self):
        self.assertIsNone(parse_power_status(1, 128, 255, 0xFFFFFFFF))
        self.assertIsNone(parse_power_status(255, 255, 255, 0xFFFFFFFF))


class ClockTest(unittest.TestCase):
    def test_never_raises(self):
        value = CpuClock().read()
        self.assertTrue(value is None or value > 0)


def snap(t, cpu, ram):
    return {"time": t, "system": {"cpu": {"percent": cpu}, "ram": {"percent": ram}}}


class HourTest(unittest.TestCase):
    def test_one_point_per_hour_step_and_only_the_last_hour(self):
        h = history.History()
        for t in range(0, 2 * 3600, 5):
            h.add(snap(t, 20, 60))
        hour = h.read()["hour"]
        self.assertEqual(hour["series"], ["cpu", "ram"])
        stamps = [p[0] for p in hour["points"]]
        self.assertTrue(all(b - a >= history.HOUR_STEP for a, b in zip(stamps, stamps[1:])))
        self.assertGreaterEqual(stamps[0], stamps[-1] - history.HOUR_WINDOW)
        self.assertEqual(hour["points"][-1][1:], [20, 60])
