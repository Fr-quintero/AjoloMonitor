"""Google sign-in and the Calendar API path of the agenda (AJOLOCODE fork, 6.3). No network."""

from __future__ import annotations

import json
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from email.message import Message
from pathlib import Path
from unittest import mock

from ajolomonitor import google_auth
from ajolomonitor.agenda import AgendaSource, api_events
from ajolomonitor.google_auth import GoogleAuth

CLIENT = {"installed": {"client_id": "id.apps.googleusercontent.com", "client_secret": "s3cret"}}


class AuthTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "client.json").write_text(json.dumps(CLIENT), encoding="utf-8")
        self.posts = []
        patcher = mock.patch.object(google_auth.envfile, "get", return_value=None)  # not the real .env
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def auth(self, answers, opened=None):
        def post(url, fields):
            self.posts.append((url, dict(fields)))
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        return GoogleAuth(self.dir / "token.json", self.dir / "client.json", post=post,
                          open_browser=lambda url: (opened.append(url) if opened is not None else None) or True)

    def test_without_client_nothing_opens(self):
        auth = GoogleAuth(self.dir / "token.json", self.dir / "missing.json", open_browser=lambda u: self.fail())
        self.assertIn("cliente OAuth", auth.start_login())
        self.assertEqual(auth.status(), {"client": False, "signed_in": False, "account": None, "login": None})

    def test_full_login_through_the_loopback(self):
        opened = []
        auth = self.auth([{"access_token": "A1", "refresh_token": "R1", "expires_in": 3600}], opened)
        self.assertIsNone(auth.start_login())
        url = urllib.parse.urlparse(opened[0])
        q = urllib.parse.parse_qs(url.query)
        self.assertEqual(q["scope"], [google_auth.SCOPE])          # read-only calendar, nothing else
        self.assertEqual(q["code_challenge_method"], ["S256"])
        redirect = q["redirect_uri"][0]
        self.assertTrue(redirect.startswith("http://127.0.0.1:"))
        # a wrong state is refused, then Google comes back with the code
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(redirect + "?code=x&state=wrong", timeout=5)
        page = urllib.request.urlopen(redirect + "?code=C0DE&state=" + q["state"][0], timeout=5).read().decode()
        self.assertIn("Listo", page)
        for _ in range(50):
            if auth.signed_in() and auth.login_state is None:
                break
            time.sleep(0.05)
        self.assertTrue(auth.signed_in())
        sent = self.posts[0][1]
        self.assertEqual((sent["code"], sent["grant_type"]), ("C0DE", "authorization_code"))
        self.assertIn("code_verifier", sent)
        self.assertEqual(auth.access_token(), "A1")  # still fresh: no new request
        self.assertEqual(len(self.posts), 1)

    def test_refresh_and_revoked(self):
        (self.dir / "token.json").write_text(json.dumps({"refresh_token": "R1", "access_token": "old",
                                                         "expires_at": time.time() - 5}), encoding="utf-8")
        revoked = urllib.error.HTTPError(google_auth.TOKEN_URL, 400, "invalid_grant", Message(), None)
        auth = self.auth([{"access_token": "A2", "expires_in": 3600}, revoked])
        self.assertEqual(auth.access_token(), "A2")
        self.assertEqual(self.posts[0][1]["grant_type"], "refresh_token")
        data = json.loads((self.dir / "token.json").read_text(encoding="utf-8"))
        data["expires_at"] = 0
        (self.dir / "token.json").write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(PermissionError):
            auth.access_token()

    def test_logout_forgets_and_revokes(self):
        (self.dir / "token.json").write_text(json.dumps({"refresh_token": "R1"}), encoding="utf-8")
        auth = self.auth([{}])
        auth.logout()
        self.assertFalse(auth.signed_in())
        self.assertEqual(self.posts, [(google_auth.REVOKE_URL, {"token": "R1"})])


class ApiAgendaTest(unittest.TestCase):
    def test_api_events_shape(self):
        now = datetime.now().astimezone()
        later = (now + timedelta(hours=1)).isoformat()
        items = [{"id": "1", "summary": "Junta", "start": {"dateTime": later}, "end": {"dateTime": later}},
                 {"id": "2", "summary": "Festivo", "start": {"date": now.strftime("%Y-%m-%d")}},
                 {"id": "3", "status": "cancelled", "start": {"dateTime": later}},
                 {"id": "4", "summary": "Roto", "start": {"dateTime": "ayer"}}]
        got = api_events(items)
        self.assertEqual([(e["title"], e["all_day"]) for e in got], [("Junta", False), ("Festivo", True)])

    def test_reads_every_checked_calendar_and_wins_over_ics(self):
        soon = (datetime.now().astimezone() + timedelta(hours=1)).isoformat()
        calls = []

        def api_get(path, token, params):
            calls.append(path)
            if path == "/users/me/calendarList":
                return {"items": [{"id": "luis@example.com", "primary": True},
                                  {"id": "es.mexican#holiday@group.v.calendar.google.com"},
                                  {"id": "oculto", "selected": False}]}
            name = "Cita" if "luis" in path else "Festivo"
            return {"items": [{"id": name, "summary": name, "start": {"dateTime": soon}}]}

        google = mock.Mock()
        google.access_token.return_value = "T"
        src = AgendaSource(fetch=lambda u: self.fail("iCal not used"), urls=lambda: "https://x/basic.ics",
                           background=False, google=google, api_get=api_get)
        src.refresh()
        data = src.read()
        self.assertEqual(data["state"], "ok")
        self.assertEqual(sorted(e["title"] for e in data["events"]), ["Cita", "Festivo"])
        self.assertNotIn("/calendars/oculto/events", calls)
        self.assertIn("/calendars/es.mexican%23holiday%40group.v.calendar.google.com/events", calls)
        google.remember_account.assert_called_once_with("luis@example.com")

    def test_expired_sign_in_asks_again(self):
        google = mock.Mock()
        google.access_token.side_effect = PermissionError("expired")
        src = AgendaSource(urls=lambda: None, background=False, google=google)
        src.refresh()
        self.assertEqual(src.read()["state"], "no_login")


if __name__ == "__main__":
    unittest.main()
