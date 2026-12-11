"""Today's and tomorrow's agenda from Google Calendar (AJOLOCODE fork, 6.3). Read-only.

Two ways, the first one that is set up wins:
1. Signed in with Google on this PC (google_auth.py, the PC window's "Agenda" tab): the
   Calendar API, read-only scope, every calendar checked in Google Calendar.
2. Without signing in: Google Calendar gives each calendar a "secret address
in iCal format" (Settings > your calendar > Integrate calendar). That URL goes in .env as
GOOGLE_CALENDAR_ICS (several calendars: separate them with spaces). It can only READ, it
never writes to the calendar, and it is never shown on the page or saved anywhere else.

Refreshed every 15 minutes in its own thread; without internet the last good agenda stays,
with its time. Recurring events (RRULE) are expanded for the common cases Google writes:
DAILY / WEEKLY (BYDAY) / MONTHLY / YEARLY with INTERVAL, COUNT, UNTIL and EXDATE; moved or
cancelled single occurrences (RECURRENCE-ID) are respected.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Callable, Iterator, Optional

from . import __version__, envfile
from .config import WORKSHOP_WORDS
from .google_auth import GoogleAuth
from .shapes import Json
from .update import ssl_context

KEY_NAME = "GOOGLE_CALENDAR_ICS"
REFRESH = 900  # seconds: every 15 minutes, not on every refresh of the page
MAX_EVENTS = 8
MAX_OCCURRENCES = 2000  # safety net for a runaway rule
_DAYS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}

Fetch = Callable[[str], str]


def _fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": f"AjoloMonitor/{__version__}"})
    with urllib.request.urlopen(req, timeout=20, context=ssl_context()) as resp:
        body: bytes = resp.read()
    return body.decode("utf-8", "replace")


def _zone(name: Optional[str]) -> Optional[tzinfo]:
    if not name:
        return None
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:  # unknown zone or no tz database: treat it as the PC's local time
        return None


def _unfold(text: str) -> list[str]:
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        elif raw:
            lines.append(raw)
    return lines


def _prop(line: str) -> tuple[str, dict[str, str], str]:
    head, _, value = line.partition(":")
    parts = head.split(";")
    params = {}
    for p in parts[1:]:
        k, _, v = p.partition("=")
        params[k.upper()] = v.strip('"')
    return parts[0].upper(), params, value


def _text(value: str) -> str:
    return value.replace("\\n", " ").replace("\\N", " ").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\")


def _when(value: str, params: dict[str, str]) -> tuple[datetime, bool]:
    """(local naive-free aware datetime, all_day)."""
    value = value.strip()
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
        d = datetime.strptime(value[:8], "%Y%m%d")
        return d.astimezone(), True  # midnight, PC's local time
    if value.endswith("Z"):
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc), False
    naive = datetime.strptime(value[:15], "%Y%m%dT%H%M%S")
    zone = _zone(params.get("TZID"))
    return (naive.replace(tzinfo=zone) if zone else naive.astimezone()), False


def parse_events(text: str) -> list[Json]:
    """Raw VEVENTs: {uid, title, start, end, all_day, rrule, exdates, recurrence_id, cancelled}."""
    events: list[Json] = []
    current: Optional[Json] = None
    for line in _unfold(text):
        if line == "BEGIN:VEVENT":
            current = {"exdates": set(), "rrule": None, "recurrence_id": None, "end": None}
            continue
        if current is None:
            continue
        if line == "END:VEVENT":
            if "start" in current:
                events.append(current)
            current = None
            continue
        name, params, value = _prop(line)
        try:
            if name == "SUMMARY":
                current["title"] = _text(value)
            elif name == "UID":
                current["uid"] = value
            elif name == "DTSTART":
                current["start"], current["all_day"] = _when(value, params)
            elif name == "DTEND":
                current["end"] = _when(value, params)[0]
            elif name == "RRULE":
                current["rrule"] = dict(p.partition("=")[::2] for p in value.split(";") if "=" in p)
            elif name == "EXDATE":
                for v in value.split(","):
                    current["exdates"].add(_when(v, params)[0].timestamp())
            elif name == "RECURRENCE-ID":
                current["recurrence_id"] = _when(value, params)[0].timestamp()
            elif name == "STATUS":
                current["cancelled"] = value.upper() == "CANCELLED"
        except ValueError:
            continue  # one odd property doesn't lose the event
    return events


def _add_months(d: datetime, months: int) -> Optional[datetime]:
    y, m = divmod(d.month - 1 + months, 12)
    try:
        return d.replace(year=d.year + y, month=m + 1)
    except ValueError:  # the 31st in a 30-day month: that month has no occurrence
        return None


def _occurrences(ev: Json, until: datetime, since: Optional[datetime] = None) -> Iterator[datetime]:
    """Occurrences up to `until`. Without COUNT, a long-running rule jumps close to `since`
    first, so an event repeating daily for years doesn't run into MAX_OCCURRENCES."""
    start: datetime = ev["start"]
    rule = ev.get("rrule")
    if not rule:
        yield start
        return
    freq = rule.get("FREQ", "")
    interval = max(1, int(rule.get("INTERVAL", "1") or 1))
    count = int(rule["COUNT"]) if rule.get("COUNT", "").isdigit() else None
    end = until
    if rule.get("UNTIL"):
        try:
            end = min(end, _when(rule["UNTIL"], {})[0])
        except ValueError:
            pass
    made = 0
    skip = 0  # whole intervals jumped over (only without COUNT: COUNT needs every one counted)
    if count is None and since is not None and since > start:
        unit = {"DAILY": 1, "WEEKLY": 7}.get(freq)
        if unit:
            skip = max(0, (since - start).days // (unit * interval) - 1)
    if freq == "WEEKLY":
        days = sorted(_DAYS[d[-2:]] for d in rule.get("BYDAY", "").split(",") if d[-2:] in _DAYS) or [start.weekday()]
        week = start - timedelta(days=start.weekday()) + timedelta(weeks=skip * interval)
        while made < MAX_OCCURRENCES:
            for wd in days:
                day = week + timedelta(days=wd)
                if day < start:
                    continue
                if day > end or (count is not None and made >= count):
                    return
                made += 1
                yield day
            week += timedelta(weeks=interval)
        return
    step = skip if freq == "DAILY" else 0
    while made < MAX_OCCURRENCES:
        if freq == "DAILY":
            at: Optional[datetime] = start + timedelta(days=step * interval)
        elif freq == "MONTHLY":
            at = _add_months(start, step * interval)
        elif freq == "YEARLY":
            at = _add_months(start, 12 * step * interval)
        else:  # a rule we don't expand: only the first one
            yield start
            return
        step += 1
        if at is None:
            continue
        if at > end or (count is not None and made >= count):
            return
        made += 1
        yield at


def upcoming(events: list[Json], now: Optional[datetime] = None, limit: int = MAX_EVENTS) -> list[Json]:
    """What's left of today plus all of tomorrow, in order: [{title, start, end, all_day, day}]."""
    now = now or datetime.now().astimezone()
    today = now.date()
    window_end = datetime.combine(today + timedelta(days=2), datetime.min.time()).astimezone()
    moved = {(e.get("uid"), e["recurrence_id"]) for e in events if e.get("recurrence_id") is not None}
    out: list[Json] = []
    for ev in events:
        if ev.get("cancelled"):
            continue
        length = (ev["end"] - ev["start"]) if ev.get("end") else (timedelta(days=1) if ev.get("all_day") else timedelta(0))
        for at in _occurrences(ev, window_end, now - timedelta(days=2)):
            stamp = at.timestamp()
            if ev.get("recurrence_id") is None and (stamp in ev["exdates"] or (ev.get("uid"), stamp) in moved):
                continue
            finish = at + length
            if finish <= now if length else at < now:
                continue  # already over
            if at >= window_end:
                continue
            local = at.astimezone()
            day = local.date() if not ev.get("all_day") else at.date()
            if day > today + timedelta(days=1):
                continue
            title = ev.get("title") or "(sin título)"
            out.append({"title": title, "start": stamp,
                        "end": finish.timestamp(), "all_day": bool(ev.get("all_day")),
                        "day": "today" if day <= today else "tomorrow",
                        # Saturdays: the workshop's maintenance jobs get their own group
                        "workshop": day.weekday() == 5 and any(w in title.lower() for w in WORKSHOP_WORDS)})
    out.sort(key=lambda e: (e["day"] != "today", not e["all_day"], e["start"]))
    return out[:limit]


API = "https://www.googleapis.com/calendar/v3"


def _api_time(value: Json) -> tuple[datetime, bool]:
    """A Calendar API start/end ({"dateTime": ...} or {"date": ...}) -> (datetime, all_day)."""
    if value.get("dateTime"):
        return datetime.fromisoformat(str(value["dateTime"]).replace("Z", "+00:00")).astimezone(), False
    return datetime.strptime(str(value["date"]), "%Y-%m-%d").astimezone(), True


def api_events(items: list[Json]) -> list[Json]:
    """Calendar API events (already expanded, singleEvents=true) in parse_events()' shape."""
    out: list[Json] = []
    for item in items:
        if not isinstance(item, dict) or item.get("status") == "cancelled":
            continue
        try:
            start, all_day = _api_time(item.get("start") or {})
            end = _api_time(item["end"])[0] if isinstance(item.get("end"), dict) else None
        except (KeyError, ValueError, TypeError):
            continue
        out.append({"uid": item.get("id"), "title": str(item.get("summary") or ""), "start": start, "end": end,
                    "all_day": all_day, "rrule": None, "exdates": set(), "recurrence_id": None})
    return out


def _api_get(path: str, token: str, params: Json) -> Json:
    url = API + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token,
                                               "User-Agent": f"AjoloMonitor/{__version__}"})
    with urllib.request.urlopen(req, timeout=20, context=ssl_context()) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("unexpected answer")
    return data


class AgendaSource:
    name = "agenda"

    def __init__(self, fetch: Fetch = _fetch, urls: Callable[[], Optional[str]] = lambda: envfile.get(KEY_NAME),
                 refresh: float = REFRESH, background: bool = True, google: Optional[GoogleAuth] = None,
                 api_get: Callable[[str, str, Json], Json] = _api_get,
                 enabled: Callable[[], bool] = lambda: True) -> None:
        self.fetch = fetch
        # AJOLOCODE fork: with the "Hoy" screen off nothing is fetched (no thread, no calendar)
        self.enabled = enabled
        self.urls = urls
        self.google = google
        self.api_get = api_get
        self.refresh_every = refresh
        self.background = background
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self.state = "loading"
        self.events: list[Json] = []       # raw, re-filtered on every read (time moves on)
        self.updated_at: Optional[float] = None

    def _from_google(self, token: str) -> list[Json]:
        now = datetime.now().astimezone()
        start = datetime.combine(now.date(), datetime.min.time()).astimezone()
        params = {"timeMin": start.isoformat(), "timeMax": (start + timedelta(days=2)).isoformat(),
                  "singleEvents": "true", "orderBy": "startTime", "maxResults": "50"}
        calendars = self.api_get("/users/me/calendarList", token, {"minAccessRole": "reader"}).get("items") or []
        events: list[Json] = []
        for cal in calendars:
            if not isinstance(cal, dict) or not cal.get("id") or cal.get("selected") is False:
                continue
            if cal.get("primary") and self.google is not None:
                self.google.remember_account(str(cal["id"]))
            path = "/calendars/" + urllib.parse.quote(str(cal["id"]), safe="") + "/events"
            events.extend(api_events(self.api_get(path, token, params).get("items") or []))
        return events

    def refresh(self) -> None:
        raw = (self.urls() or "").split()
        events: list[Json] = []
        try:
            token = self.google.access_token() if self.google is not None else None
            if token:
                events = self._from_google(token)
            elif raw:
                for url in raw:
                    events.extend(parse_events(self.fetch(url)))
            else:
                with self._lock:
                    self.state, self.events, self.updated_at = "no_login", [], None
                return
        except PermissionError:  # the Google sign-in was revoked or expired
            with self._lock:
                self.state, self.events, self.updated_at = "no_login", [], None
            return
        except urllib.error.HTTPError as e:
            # 403 from the API usually means "Google Calendar API" isn't enabled in the project
            state = "api_off" if e.code == 403 and "googleapis" in str(e.url) else \
                "bad_key" if e.code in (401, 403, 404) else "error"
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            state = "offline"
        except ValueError:
            state = "error"
        else:
            with self._lock:
                self.state, self.events, self.updated_at = "ok", events, time.time()
            return
        with self._lock:  # keep the last good agenda
            self.state = state

    def _loop(self) -> None:
        last = None
        while True:
            if not self.enabled():
                last = None  # turned back on later: fetch right away
            elif last is None or time.monotonic() - last >= self.refresh_every:
                self.refresh()
                last = time.monotonic()
            time.sleep(min(5.0, self.refresh_every))

    def read(self) -> Json:
        if not self.enabled():
            return {"installed": True, "state": "off", "updated_at": None, "events": [],
                    "today": date.today().isoformat()}
        if self.background and self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="agenda", daemon=True)
            self._thread.start()
        with self._lock:
            events, state, updated = list(self.events), self.state, self.updated_at
        return {"installed": True, "state": state, "updated_at": updated,
                "events": upcoming(events) if events else [], "today": date.today().isoformat()}
