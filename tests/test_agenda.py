"""Agenda from a Google Calendar iCal address (AJOLOCODE fork, 6.3). No network."""

from __future__ import annotations

import unittest
import urllib.error
from email.message import Message
from datetime import datetime, timedelta, timezone

from ajolomonitor.agenda import AgendaSource, parse_events, upcoming

NOW = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc).astimezone()


def ics(*events: str) -> str:
    return "BEGIN:VCALENDAR\r\n" + "".join("BEGIN:VEVENT\r\n" + e.strip().replace("\n", "\r\n") + "\r\nEND:VEVENT\r\n"
                                           for e in events) + "END:VCALENDAR\r\n"


def stamp(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


class UpcomingTest(unittest.TestCase):
    def titles(self, text, now=NOW):
        return [(e["day"], e["title"]) for e in upcoming(parse_events(text), now)]

    def test_today_and_tomorrow_only_and_not_past(self):
        text = ics(
            f"UID:a\nSUMMARY:Pasado\nDTSTART:{stamp(NOW - timedelta(hours=2))}\nDTEND:{stamp(NOW - timedelta(hours=1))}",
            f"UID:b\nSUMMARY:En curso\nDTSTART:{stamp(NOW - timedelta(minutes=30))}\nDTEND:{stamp(NOW + timedelta(minutes=30))}",
            f"UID:c\nSUMMARY:Junta\\, cliente\nDTSTART:{stamp(NOW + timedelta(hours=1))}",
            f"UID:d\nSUMMARY:Mañana\nDTSTART:{stamp(NOW + timedelta(days=1))}",
            f"UID:e\nSUMMARY:Pasado mañana\nDTSTART:{stamp(NOW + timedelta(days=2, hours=1))}",
        )
        self.assertEqual(self.titles(text), [("today", "En curso"), ("today", "Junta, cliente"), ("tomorrow", "Mañana")])

    def test_all_day_and_cancelled(self):
        day = NOW.strftime("%Y%m%d")
        text = ics(f"UID:x\nSUMMARY:Festivo\nDTSTART;VALUE=DATE:{day}",
                   f"UID:y\nSUMMARY:Cancelada\nSTATUS:CANCELLED\nDTSTART:{stamp(NOW + timedelta(hours=1))}")
        self.assertEqual(self.titles(text), [("today", "Festivo")])
        self.assertTrue(upcoming(parse_events(text), NOW)[0]["all_day"])

    def test_weekly_rule_from_years_ago_with_exdate_and_moved(self):
        first = NOW.replace(year=2019) + timedelta(hours=2)
        while first.weekday() != NOW.weekday():
            first += timedelta(days=1)
        tomorrow = NOW + timedelta(days=1, hours=2)
        days = ",".join(["MO", "TU", "WE", "TH", "FR", "SA", "SU"][d] for d in (NOW.weekday(), tomorrow.weekday()))
        text = ics(f"UID:w\nSUMMARY:Semanal\nDTSTART:{stamp(first)}\nRRULE:FREQ=WEEKLY;BYDAY={days}\n"
                   f"EXDATE:{stamp(tomorrow)}",
                   # today's occurrence moved one hour later
                   f"UID:w\nSUMMARY:Semanal (movida)\nRECURRENCE-ID:{stamp(NOW + timedelta(hours=2))}\n"
                   f"DTSTART:{stamp(NOW + timedelta(hours=3))}")
        self.assertEqual(self.titles(text), [("today", "Semanal (movida)")])

    def test_daily_for_years_and_count(self):
        start = (NOW - timedelta(days=3000)).replace(hour=NOW.hour, minute=0) + timedelta(hours=1)
        text = ics(f"UID:d\nSUMMARY:Diaria\nDTSTART:{stamp(start)}\nRRULE:FREQ=DAILY",
                   f"UID:c\nSUMMARY:Ya acabó\nDTSTART:{stamp(start)}\nRRULE:FREQ=DAILY;COUNT=3")
        self.assertEqual(self.titles(text), [("today", "Diaria"), ("tomorrow", "Diaria")])

    def test_saturday_workshop(self):
        sat = NOW
        while sat.weekday() != 5:
            sat += timedelta(days=1)
        sat = sat.replace(hour=8)
        text = ics(f"UID:t\nSUMMARY:Mantenimiento laptop Juan\nDTSTART:{stamp(sat + timedelta(hours=2))}",
                   f"UID:o\nSUMMARY:Comida\nDTSTART:{stamp(sat + timedelta(hours=5))}")
        got = {e["title"]: e["workshop"] for e in upcoming(parse_events(text), sat)}
        self.assertEqual(got, {"Mantenimiento laptop Juan": True, "Comida": False})
        weekday = sat - timedelta(days=2)  # a Thursday: the same title is just an event
        text = ics(f"UID:t\nSUMMARY:Mantenimiento\nDTSTART:{stamp(weekday + timedelta(hours=2))}")
        self.assertFalse(upcoming(parse_events(text), weekday)[0]["workshop"])

    def test_folded_lines_and_garbage(self):
        text = ics(f"UID:f\nSUMMARY:Una línea muy\n  larga\nDTSTART:{stamp(NOW + timedelta(hours=1))}",
                   "UID:g\nSUMMARY:Sin fecha", "UID:h\nSUMMARY:Fecha rota\nDTSTART:2026XX")
        self.assertEqual(self.titles(text), [("today", "Una línea muy larga")])


class SourceTest(unittest.TestCase):
    def test_screen_off_loads_nothing(self):
        # AJOLOCODE fork: with "Hoy" off there's no thread and no calendar request at all
        src = AgendaSource(fetch=lambda u: self.fail("fetched while off"), urls=lambda: "https://x/a.ics",
                           enabled=lambda: False)
        out = src.read()
        self.assertEqual((out["state"], out["events"]), ("off", []))
        self.assertIsNone(src._thread)

    def test_no_url_offline_keeps_last(self):
        self.assertEqual(AgendaSource(urls=lambda: None, background=False).read()["state"], "loading")
        src = AgendaSource(urls=lambda: "", background=False)
        src.refresh()
        self.assertEqual(src.read()["state"], "no_login")

        good = ics(f"UID:a\nSUMMARY:Cita\nDTSTART:{stamp(datetime.now().astimezone() + timedelta(hours=1))}")
        answers = [good]
        def fetch(url):
            if answers:
                return answers.pop()
            raise urllib.error.URLError("no network")
        src = AgendaSource(fetch=fetch, urls=lambda: "https://example.invalid/basic.ics", background=False)
        src.refresh()
        self.assertEqual(src.read()["state"], "ok")
        src.refresh()  # offline now: the last agenda stays, marked offline
        data = src.read()
        self.assertEqual(data["state"], "offline")
        self.assertEqual([e["title"] for e in data["events"]], ["Cita"])

    def test_private_url_rejected(self):
        def fetch(url):
            raise urllib.error.HTTPError(url, 404, "nope", Message(), None)
        src = AgendaSource(fetch=fetch, urls=lambda: "https://example.invalid/x.ics", background=False)
        src.refresh()
        self.assertEqual(src.read()["state"], "bad_key")


if __name__ == "__main__":
    unittest.main()
