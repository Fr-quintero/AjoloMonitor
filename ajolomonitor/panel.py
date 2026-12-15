"""The PC window: what's missing (with a button to fix it), who is connected and pairing.

The server answers /panel/state and /panel/action to this machine only, and only with
the window's key: a phone on USB also reaches the agent as localhost (adb reverse), and
any app on it could otherwise press these buttons. AjoloMonitor opens the window as
panel.html#key=..., the page sends the key back with every request, and it's kept in
~/.ajolomonitor/panel.key so a second start (or the tray) opens a window that works.
Checks are built from the latest data snapshot, so they show what the dashboard gets.
"""

from __future__ import annotations

import functools
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable, Optional

try:
    import qrcode
except ImportError:  # a git checkout updated without reinstalling: no QR, the code still works
    qrcode = None  # type: ignore[assignment]

from . import autostart, google_auth, lhm, names
from .sensors import LibreHardwareMonitor, lhm_url
from .shapes import Check, Json

if TYPE_CHECKING:
    from .config import ConfigStore
    from .pairing import Pairing
    from .server import Hub
    from .usb import UsbBridge

KEY_FILE = Path.home() / ".ajolomonitor" / "panel.key"


def panel_key(path: Path = KEY_FILE, rotate: bool = False) -> str:
    """The PC window's key, made once and kept (only this user can read it).
    With rotate=True a fresh key replaces the kept one, so every window or
    history entry holding the old key stops working (audit 2026-12-15)."""
    if not rotate:
        try:
            key = path.read_text(encoding="utf-8").strip()
            if len(key) >= 20:
                return key
        except OSError:
            pass
    key = secrets.token_urlsafe(24)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(key, encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return key


# Shown as the device name; modern browsers hide the phone model, so this stays generic.
_SYSTEMS = (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("CrOS", "ChromeOS"),
            ("Windows", "Windows"), ("Macintosh", "Mac"), ("Linux", "Linux"))
_BROWSERS = (("SamsungBrowser", "Samsung Internet"), ("Edg/", "Edge"), ("OPR/", "Opera"),
             ("Firefox", "Firefox"), ("Chrome", "Chrome"), ("Safari", "Safari"))


def describe_agent(agent: Optional[str]) -> str:
    """'Mozilla/5.0 (Linux; Android 14; SM-A556E) ... Chrome/120' -> 'Android (SM-A556E) · Chrome'."""
    agent = agent or ""
    system = next((name for key, name in _SYSTEMS if key in agent), "Device")
    model = re.search(r"Android [\d.]+; ([^;)]+)\)", agent)
    if system == "Android" and model and model.group(1).strip() not in ("K", "wv"):
        system += f" ({model.group(1).strip()})"
    browser = next((name for key, name in _BROWSERS if key in agent), None)
    return system + (f" · {browser}" if browser else "")


@functools.lru_cache(maxsize=2)
def pairing_qr(url: str) -> list[list[bool]]:
    """QR modules (True = dark, quiet border included) for the phone address with the code
    in its fragment; the window draws them. The code changes only after a pairing: cached."""
    if qrcode is None:
        return []
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    return qr.get_matrix()


def _mobile(agent: Optional[str]) -> bool:
    return any(key in (agent or "") for key in ("Android", "iPhone", "iPad", "Mobile"))


class Panel:
    def __init__(self, pairing: Optional[Pairing] = None, bridge: Optional[UsbBridge] = None, usb: bool = True,
                 info: Optional[Json] = None, local_url: str = "", autostart_args: Iterable[str] = (),
                 config: Optional[ConfigStore] = None, key: Optional[str] = None,
                 key_path: Optional[Path] = None) -> None:
        self.pairing = pairing
        self.key = key or secrets.token_urlsafe(24)  # see panel_key()
        self.key_path = key_path  # where the key is kept, so rotation persists
        self.config = config
        self.bridge = bridge
        self.usb = usb  # False with --no-usb
        self.info = info or {}
        self.local_url = local_url
        self.autostart_args = list(autostart_args)
        self.hub: Optional[Hub] = None  # set by server.serve()
        self.message: Optional[str] = None  # result of the last action, shown once
        self.reachable: dict[str, float] = {}  # PC name -> when a phone last reached AjoloMonitor by it

    def allows(self, key: Optional[str]) -> bool:
        """The request carries the window's key."""
        return bool(key) and secrets.compare_digest(str(key), self.key)

    def name_works(self, name: str) -> None:
        self.reachable[name] = time.time()

    def addresses(self) -> list[Json]:
        """The PC's names (the ones a phone has reached first) and its IP, as URLs."""
        port = self.local_url.rsplit(":", 1)[-1] if self.local_url.count(":") == 2 else "8765"
        found = [{"url": f"http://{name}:{port}", "works": name in self.reachable}
                 for name in names.candidates()]
        found.sort(key=lambda a: not a["works"])
        return found

    # ---- state ---------------------------------------------------------------

    def state(self, clients: list[Json]) -> Json:
        snapshot = self.hub.snapshot if self.hub else {}
        message, self.message = self.message, None
        phone_url = self.info.get("phone_url")
        code = self.pairing.code if self.pairing else None
        # In the fragment, the code isn't sent to the server in the first request (the page
        # reads it and pairs as if typed). Without Wi-Fi there's nothing to scan.
        qr = pairing_qr(f"{str(phone_url).rstrip('/')}/#pair={code}") if phone_url and code else []
        return {
            "version": self.info.get("version"),
            "phone_url": self.info.get("phone_url"),
            "names": self.addresses() if self.info.get("phone_url") else [],
            "local_url": self.local_url,
            "code": code,
            "pairing_qr": qr,
            "checks": self.checks(snapshot),
            "devices": self.devices(clients),
            "waiting": self._waiting(),
            "autostart": bool(autostart.status()),
            "google": google_auth.shared().status(),  # AJOLOCODE fork (6.3): the Agenda tab
            "autostart_label": "Start with Windows" if sys.platform == "win32" else "Start when I log in",
            "message": message,
        }

    def _waiting(self) -> Optional[Json]:
        waiting = self.pairing.waiting() if self.pairing else None
        if not waiting:
            return None
        return {"name": describe_agent(waiting["device"]), "address": waiting["address"],
                "ago": int(time.time() - waiting["at"])}

    def devices(self, clients: list[Json]) -> Json:
        """What's connected now (open dashboards), the paired Wi-Fi device and USB phones."""
        usb_phones = dict(self.bridge.phones) if self.bridge else {}
        batteries = self.bridge.batteries if self.bridge else {}
        open_now = []
        for client in clients:
            agent = client.get("agent", "")
            if client.get("local") and _mobile(agent):
                kind = "usb"  # adb reverse: the phone reaches the PC through the cable
            elif client.get("local"):
                kind = "pc"
            else:
                kind = "wifi"
            open_now.append({"kind": kind, "name": describe_agent(agent), "address": client.get("address"),
                             "since": int(time.time() - client.get("since", time.time()))})
        phones = []
        for serial, model in usb_phones.items():
            battery = batteries.get(serial) or {}
            phones.append({"model": model, "level": battery.get("level"), "temp": battery.get("temp")})
        paired = []
        if self.pairing:
            for device in self.pairing.devices():
                paired.append({"name": describe_agent(device["device"]), "address": device.get("address"),
                               "added": device.get("added")})
        return {"open": open_now, "usb": phones, "paired": paired}

    def checks(self, snapshot: Json) -> list[Check]:
        """[{"id", "status": ok|warn|error|info, "title", "detail", "action": {"id", "label"}|None}]"""
        system = snapshot.get("system") or {}
        items = [self._sensors_check(system), self._gpu_check(system),
                 self._usb_check(), self._wifi_check(), self._claude_check(snapshot)]
        return [item for item in items if item]

    @staticmethod
    def _check(id: str, status: str, title: str, detail: str = "", action: Optional[str] = None,
               label: str = "") -> Check:
        return {"id": id, "status": status, "title": title, "detail": detail,
                "action": {"id": action, "label": label} if action else None}

    def _sensors_check(self, system: Json) -> Check:
        cpu = system.get("cpu") or {}
        temp = cpu.get("temp")
        if sys.platform == "win32":
            if temp is not None:
                return self._check("sensors", "ok", "CPU sensors",
                                   f"LibreHardwareMonitor is running · CPU {round(temp)} °C")
            exe = lhm.find()
            if not exe:
                return self._check("sensors", "error", "CPU sensors",
                                   "CPU temperature, clocks and fans need LibreHardwareMonitor (free).",
                                   "lhm_install", "Install")
            if not lhm.running():
                return self._check("sensors", "warn", "CPU sensors",
                                   "LibreHardwareMonitor is installed but closed. Windows will ask for "
                                   "admin rights to open it.", "lhm_start", "Open it")
            # AJOLOCODE fork (9): it may be running fine and this PC simply not expose the sensor
            reading = LibreHardwareMonitor(lhm_url()).read()
            if reading is not None:
                return self._check("sensors", "info", "CPU sensors",
                                   "LibreHardwareMonitor is running, but this PC's CPU doesn't report a "
                                   "temperature (common on laptops), so Hardware shows no temperature or fans.")
            return self._check("sensors", "warn", "CPU sensors",
                               "LibreHardwareMonitor is open but its web server is off: in it, "
                               "Options > Remote Web Server > Run.")
        if temp is not None:
            return self._check("sensors", "ok", "CPU sensors", f"CPU {round(temp)} °C")
        if sys.platform == "darwin":
            return self._check("sensors", "warn", "CPU sensors",
                               "No CPU temperature: install smctemp, macmon or osx-cpu-temp (see the README).")
        return self._check("sensors", "warn", "CPU sensors",
                           "No CPU temperature sensor found (on many PCs the lm-sensors package helps).")

    def _gpu_check(self, system: Json) -> Check:
        gpu = system.get("gpu")
        if gpu:
            return self._check("gpu", "ok", "GPU", gpu.get("name") or "Reading the GPU")
        detail = "No GPU data. NVIDIA cards need their driver (nvidia-smi)"
        detail += "; AMD and Intel need LibreHardwareMonitor." if sys.platform == "win32" else "."
        return self._check("gpu", "info", "GPU", detail)

    def _usb_check(self) -> Check:
        if not self.usb:
            return self._check("usb", "info", "USB cable", "Turned off (--no-usb).")
        if not self.bridge:
            if sys.platform == "win32" and shutil.which("winget"):
                return self._check("usb", "warn", "USB cable",
                                   "To use a USB cable, the PC needs adb (Android Platform Tools, free). "
                                   "Restart AjoloMonitor after installing it.", "adb_install", "Install")
            return self._check("usb", "warn", "USB cable",
                               "To use a USB cable, install adb (Android Platform Tools; see the README).")
        phones = list(self.bridge.phones.values())
        if phones:
            return self._check("usb", "ok", "USB cable", "Connected: " + ", ".join(phones))
        return self._check("usb", "ok", "USB cable",
                           "Ready: plug in an Android phone with USB debugging on.")

    def _wifi_check(self) -> Check:
        url = self.info.get("phone_url")
        if url:
            return self._check("wifi", "ok", "Wi-Fi", f"On a phone on the same network, open {url}")
        return self._check("wifi", "info", "Wi-Fi", "Off: AjoloMonitor only listens on this PC (--host).")

    @staticmethod
    def _claude_check(snapshot: Json) -> Check:
        claude = snapshot.get("claude") or {}
        if claude.get("installed"):
            return Panel._check("claude", "ok", "Claude", claude.get("name") or "Claude Code")
        return Panel._check("claude", "info", "Claude",
                            "No Claude Code found: Mis créditos shows no Claude limits.")

    # ---- actions ------------------------------------------------------------

    def act(self, action: str, data: Optional[Json] = None) -> Json:
        data = data or {}
        if action == "lhm_start":
            exe = lhm.find()
            error = lhm.start(exe) if exe else "LibreHardwareMonitor isn't installed."
            self.message = error or "Starting LibreHardwareMonitor (it goes to the tray)."
        elif action == "lhm_install":
            self.message = lhm.install() or "Installing in the console window; then click Open it."
        elif action == "adb_install":
            winget = shutil.which("winget")
            if winget:
                subprocess.Popen([winget, "install", "--id", "Google.PlatformTools", "--exact"],
                                 creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
                self.message = "Installing in the console window; then restart AjoloMonitor."
            else:
                self.message = "winget isn't available: see the README to install adb."
        elif action == "unpair" and self.pairing:
            try:
                index: Any = data.get("index")  # from the page: int() checks it
                self.pairing.remove(int(index))
            except (TypeError, ValueError):
                return {"ok": False}
            self.message = "Device removed. It will ask for the code again."
        elif action == "autostart":
            if data.get("on"):
                autostart.enable(self.autostart_args)
            else:
                autostart.disable()
        elif action == "rotate_key":
            # New key, old one dead: the window reloads itself with the key this
            # answer carries. The tray menu builds its URL from panel.key at click
            # time, and a second double-click reads panel.key from disk, so both
            # keep opening a working window.
            self.key = panel_key(self.key_path, rotate=True) if self.key_path else secrets.token_urlsafe(24)
            self.message = "Llave rotada: la anterior ya no sirve."
            return {"ok": True, "message": self.message, "panel_key": self.key}
        elif action == "dashboard":
            webbrowser.open(self.local_url)
        elif action == "banner_set" and self.config:
            text = data.get("text")
            self.config.set_banner(text if isinstance(text, str) else "")
            self.message = "Message saved." if self.config.read()["banner"] else "Message removed."
        elif action == "google_login":  # AJOLOCODE fork (6.3)
            self.message = google_auth.shared().start_login() or \
                "Se abri\u00f3 el navegador: elige tu cuenta de Google y da permiso de solo lectura."
        elif action == "google_logout":
            google_auth.shared().logout()
            self.message = "Sesi\u00f3n de Google cerrada en esta PC."
        elif action == "google_client_folder":
            os.makedirs(google_auth.HOME, exist_ok=True)
            webbrowser.open(google_auth.HOME.as_uri())
        else:
            return {"ok": False}
        return {"ok": True, "message": self.message}
