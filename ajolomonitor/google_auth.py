"""Sign in with Google on this PC to read the calendar (AJOLOCODE fork, 6.3). Read-only.

The standard flow for desktop apps (OAuth 2.0 "installed app" + PKCE + loopback):
AjoloMonitor opens the browser on Google's sign-in page, Google sends the answer back to a
one-shot address on 127.0.0.1, and the token is kept in ~/.ajolomonitor/google-token.json
(outside the repo, only this Windows user). The password never passes through AjoloMonitor.

Scope: calendar.readonly (Google's own read-only scope: it can't create, change or delete).

Google needs an "OAuth client" for any app that signs in. It's free, made once in Google
Cloud by the owner of the account, type "Desktop app":
- downloaded JSON saved as ~/.ajolomonitor/google-client.json, or
- GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env.
(For a desktop app that "secret" isn't really secret, Google says so; still, it stays out of Git.)
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Callable, Optional

from . import __version__, envfile
from .shapes import Json
from .update import ssl_context

HOME = Path.home() / ".ajolomonitor"
CLIENT_FILE = HOME / "google-client.json"
TOKEN_FILE = HOME / "google-token.json"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
SCOPE = "https://www.googleapis.com/auth/calendar.readonly"
LOGIN_TIMEOUT = 300  # seconds the browser has to come back

_DONE_PAGE = ("<!doctype html><meta charset='utf-8'><title>AjoloMonitor</title>"
              "<body style='font:18px sans-serif;background:#0b0b0b;color:#f2f2f2;padding:40px'>"
              "<h1>{title}</h1><p>{text}</p></body>")


def client(path: Path = CLIENT_FILE) -> Optional[Json]:
    """{client_id, client_secret} from .env or the downloaded JSON, or None."""
    cid, secret = envfile.get("GOOGLE_CLIENT_ID"), envfile.get("GOOGLE_CLIENT_SECRET")
    if cid and secret:
        return {"client_id": cid, "client_secret": secret}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    inner = data.get("installed") or data.get("web") if isinstance(data, dict) else None
    if isinstance(inner, dict) and inner.get("client_id") and inner.get("client_secret"):
        return {"client_id": str(inner["client_id"]), "client_secret": str(inner["client_secret"])}
    return None


def _post(url: str, fields: Json) -> Json:
    body = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/x-www-form-urlencoded", "User-Agent": f"AjoloMonitor/{__version__}"})
    with urllib.request.urlopen(req, timeout=20, context=ssl_context()) as resp:
        answer = json.loads(resp.read().decode("utf-8"))
    if not isinstance(answer, dict):
        raise ValueError("unexpected answer")
    return answer


class GoogleAuth:
    """The saved sign-in: gives a fresh access token, signs in and out."""

    def __init__(self, token_file: Path = TOKEN_FILE, client_file: Path = CLIENT_FILE,
                 post: Callable[[str, Json], Json] = _post, open_browser: Callable[[str], bool] = webbrowser.open) -> None:
        self.token_file = token_file
        self.client_file = client_file
        self.post = post
        self.open_browser = open_browser
        self._lock = threading.Lock()
        self.login_state: Optional[str] = None  # "waiting" while the browser is open, or an error
        self.account: Optional[str] = None      # the calendar owner's address, once read

    # ---- token file ------------------------------------------------------------

    def _load(self) -> Json:
        try:
            data = json.loads(self.token_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save(self, data: Json) -> None:
        self.token_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.token_file.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)  # only this user (no-op on Windows; the folder is already the user's)
        except OSError:
            pass
        os.replace(tmp, self.token_file)

    def signed_in(self) -> bool:
        return bool(self._load().get("refresh_token"))

    def status(self) -> Json:
        """For the PC window: configured? signed in? as whom? signing in now?"""
        return {"client": client(self.client_file) is not None, "signed_in": self.signed_in(),
                "account": self.account or self._load().get("account"), "login": self.login_state}

    def remember_account(self, account: str) -> None:
        with self._lock:
            data = self._load()
            if data and data.get("account") != account:
                data["account"] = account
                self._save(data)
        self.account = account

    def access_token(self) -> Optional[str]:
        """A valid access token, refreshed when needed; None when not signed in.
        Raises urllib errors (offline) and PermissionError (the sign-in was revoked)."""
        with self._lock:
            data = self._load()
            if not data.get("refresh_token"):
                return None
            if data.get("access_token") and float(data.get("expires_at", 0)) > time.time() + 60:
                return str(data["access_token"])
            creds = client(self.client_file)
            if not creds:
                return None
            try:
                answer = self.post(TOKEN_URL, {**creds, "grant_type": "refresh_token",
                                               "refresh_token": data["refresh_token"]})
            except urllib.error.HTTPError as e:
                if e.code in (400, 401):  # invalid_grant: revoked, or expired (app left in "Testing")
                    raise PermissionError("google sign-in expired") from e
                raise
            data["access_token"] = answer["access_token"]
            data["expires_at"] = time.time() + float(answer.get("expires_in", 3600))
            self._save(data)
            return str(data["access_token"])

    def logout(self) -> None:
        with self._lock:
            data = self._load()
            token = data.get("refresh_token")
            try:
                self.token_file.unlink()
            except OSError:
                pass
            self.account = None
        if token:
            try:  # tell Google too; signed out locally either way
                self.post(REVOKE_URL, {"token": token})
            except (urllib.error.URLError, OSError, ValueError):
                pass

    # ---- signing in --------------------------------------------------------------

    def start_login(self) -> Optional[str]:
        """Opens the browser and waits in a thread. Returns an error message, or None."""
        creds = client(self.client_file)
        if not creds:
            return "Falta el cliente OAuth de Google (google-client.json o GOOGLE_CLIENT_ID en .env)."
        if self.login_state == "waiting":
            return None
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(24)
        result: Json = {}

        class Back(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 (http.server's name)
                query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                if query.get("state", [""])[0] != state:
                    self.send_error(400)
                    return
                result["code"] = query.get("code", [""])[0]
                result["error"] = query.get("error", [""])[0]
                ok = bool(result["code"])
                page = _DONE_PAGE.format(
                    title="Listo" if ok else "No se inici\u00f3 sesi\u00f3n",
                    text="Ya puedes cerrar esta pesta\u00f1a. AjoloMonitor leer\u00e1 tu agenda." if ok
                    else "Google no dio permiso (" + (result["error"] or "sin c\u00f3digo") + "). Puedes intentarlo otra vez.")
                body = page.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:  # noqa: A002 (stdlib name)
                pass

        server = HTTPServer(("127.0.0.1", 0), Back)
        server.timeout = 1
        redirect = f"http://127.0.0.1:{server.server_address[1]}/"
        url = AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": creds["client_id"], "redirect_uri": redirect, "response_type": "code",
            "scope": SCOPE, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
            "access_type": "offline", "prompt": "consent"})

        def wait() -> None:
            deadline = time.time() + LOGIN_TIMEOUT
            try:
                while not result and time.time() < deadline:
                    server.handle_request()
            finally:
                server.server_close()
            if not result.get("code"):
                self.login_state = "Inicio de sesi\u00f3n cancelado o sin respuesta." if not result.get("error") \
                    else "Google no dio permiso: " + str(result["error"])
                return
            try:
                answer = self.post(TOKEN_URL, {**creds, "code": result["code"], "code_verifier": verifier,
                                               "grant_type": "authorization_code", "redirect_uri": redirect})
                if not answer.get("refresh_token"):
                    raise ValueError("no refresh token")
                with self._lock:
                    self._save({"refresh_token": answer["refresh_token"], "access_token": answer.get("access_token"),
                                "expires_at": time.time() + float(answer.get("expires_in", 3600))})
                self.login_state = None
            except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
                self.login_state = "No se pudo completar el inicio de sesi\u00f3n: " + str(e)[:80]

        self.login_state = "waiting"
        threading.Thread(target=wait, name="google-login", daemon=True).start()
        if not self.open_browser(url):
            self.login_state = None
            return "No se pudo abrir el navegador."
        return None


_shared: Optional[GoogleAuth] = None


def shared() -> GoogleAuth:
    """The one the agenda reads with and the PC window signs in with."""
    global _shared
    if _shared is None:
        _shared = GoogleAuth()
    return _shared
