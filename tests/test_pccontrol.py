"""PC control from the phone (AJOLOCODE fork, 6.4) and who may use it. No real key presses."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from ajolomonitor import pccontrol
from ajolomonitor.config import ConfigStore
from ajolomonitor.server import _local, serve


class RunTest(unittest.TestCase):
    def test_only_the_allowed_actions(self):
        done = []
        for action in pccontrol.ACTIONS:
            self.assertEqual(pccontrol.run(action, "win32", do=done.append), {"ok": True})
        self.assertEqual(done, list(pccontrol.ACTIONS))
        for bad in ("shutdown", "restart", "close", "", "kill"):
            self.assertFalse(pccontrol.run(bad, "win32", do=done.append)["ok"], bad)
        self.assertEqual(len(done), len(pccontrol.ACTIONS))  # nothing ran for the bad ones
        self.assertNotIn("shutdown", pccontrol.ACTIONS)

    def test_other_systems_do_nothing(self):
        done = []
        self.assertFalse(pccontrol.run("lock", "linux", do=done.append)["ok"])
        self.assertEqual(done, [])


class LocalTest(unittest.TestCase):
    def test_local_addresses_only(self):
        for ok in ("127.0.0.1", "::1", "192.168.1.20", "10.10.41.14", "172.16.0.5", "::ffff:192.168.0.3"):
            self.assertTrue(_local(ok), ok)
        for bad in ("8.8.8.8", "200.1.2.3", "2001:4860:4860::8888", "not an ip"):
            self.assertFalse(_local(bad), bad)


class EndpointTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = ConfigStore(Path(self.tmp.name) / "config.json")
        self.server = serve("127.0.0.1", 0, [], 60, config=self.config)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def post(self, body):
        req = urllib.request.Request(self.base + "/control", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read())

    def test_runs_through_pccontrol(self):
        with mock.patch.object(pccontrol, "run", return_value={"ok": True}) as run:
            self.assertEqual(self.post({"action": "mute"}), {"ok": True})
        run.assert_called_once_with("mute")

    def test_public_address_refused(self):
        with mock.patch("ajolomonitor.server._local", return_value=False), \
                mock.patch.object(pccontrol, "run") as run:
            with self.assertRaises(urllib.error.HTTPError) as err:
                self.post({"action": "lock"})
        self.assertEqual(err.exception.code, 401)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
