import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from ajolomonitor.config import DEFAULTS, ConfigStore
from ajolomonitor.server import serve


class StaticSource:
    name = "static"

    def read(self):
        return {"answer": 42}


class FailingSource:
    name = "broken"

    def read(self):
        raise RuntimeError("sensor exploded")


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.config = ConfigStore(Path(cls.tmp.name) / "config.json")
        sources = [StaticSource(), FailingSource(), cls.config]
        cls.server = serve("127.0.0.1", 0, sources, 0.2, cls.config)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def get(self, path):
        return urllib.request.urlopen(self.base + path, timeout=5)

    def test_serves_the_page(self):
        with self.get("/") as resp:
            self.assertIn("text/html", resp.headers["Content-Type"])
            self.assertIn(b"app.html", resp.read())
        with self.get("/app.js") as resp:
            self.assertIn("javascript", resp.headers["Content-Type"])

    def test_no_files_outside_the_web_folder(self):
        for path in ("/../server.py", "/..%2Fserver.py", "/missing.html"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.get(path)
            ctx.exception.close()
            self.assertEqual(ctx.exception.code, 404, path)

    def test_events_stream_carries_every_source(self):
        with self.get("/events") as resp:
            self.assertEqual(resp.headers["Content-Type"], "text/event-stream")
            while True:
                line = resp.readline()
                if line.startswith(b"data: "):
                    break
        data = json.loads(line[6:])
        self.assertEqual(data["static"], {"answer": 42})
        self.assertEqual(data["broken"], {"error": "sensor exploded"})  # one bad source doesn't stop the rest
        self.assertIn("theme", data["config"])
        self.assertIn("time", data)

    def test_post_config(self):
        req = urllib.request.Request(self.base + "/config", data=json.dumps({"rotate": 30}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(json.loads(resp.read())["rotate"], 30)
        self.assertEqual(self.config.read()["rotate"], 30)

    def test_post_rejects_bad_json(self):
        req = urllib.request.Request(self.base + "/config", data=b"{oops", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=5)
        ctx.exception.close()
        self.assertEqual(ctx.exception.code, 400)


if __name__ == "__main__":
    unittest.main()


class DnsRebindingTest(unittest.TestCase):
    """A website that points a name of its own at 127.0.0.1 reaches the agent from this PC,
    but under that name: it must get nothing that this PC gets without a pairing code."""

    @classmethod
    def setUpClass(cls):
        from ajolomonitor.pairing import Pairing

        cls.tmp = tempfile.TemporaryDirectory()
        cls.config = ConfigStore(Path(cls.tmp.name) / "config.json")
        cls.server = serve("127.0.0.1", 0, [cls.config], 0.2, cls.config, Pairing(Path(cls.tmp.name) / "d.json"))
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def ask(self, method, path, host, body=None):
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Host": host}
        if body is not None:
            headers["Origin"] = "http://" + host  # same origin, as a rebinding page would be
        conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        resp = conn.getresponse()
        resp.read()
        conn.close()
        return resp

    def test_other_names_get_nothing(self):
        evil = f"evil.example:{self.port}"
        for method, path, body in (("GET", "/events", None), ("GET", "/history", None), ("GET", "/names", None),
                                   ("GET", "/info", None), ("POST", "/config", {"theme": "otro"}),
                                   ("POST", "/handoff", {})):
            self.assertIn(self.ask(method, path, evil, body).status, (401, 403), path)
        self.assertEqual(self.config.read()["theme"], DEFAULTS["theme"])

    def test_localhost_still_works(self):
        for host in (f"localhost:{self.port}", f"127.0.0.1:{self.port}", "localhost"):
            self.assertEqual(self.ask("GET", "/history", host).status, 200, host)

    def test_whoami_cors_only_for_local_origins(self):
        # Audit 2026-12-15: same port is not enough; a public origin served on
        # this port must not be able to fingerprint AjoloMonitor.
        import http.client

        def whoami(origin):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            conn.request("GET", "/whoami", headers={"Host": f"localhost:{self.port}", "Origin": origin})
            resp = conn.getresponse()
            resp.read()
            conn.close()
            return resp.headers.get("Access-Control-Allow-Origin")

        self.assertIsNone(whoami(f"http://evil.example:{self.port}"))
        self.assertIsNone(whoami(f"http://8.8.8.8:{self.port}"))
        self.assertEqual(whoami(f"http://localhost:{self.port}"), f"http://localhost:{self.port}")
        self.assertEqual(whoami(f"http://192.168.0.10:{self.port}"), f"http://192.168.0.10:{self.port}")

    def test_pages_cant_be_framed_by_other_sites(self):
        resp = self.ask("GET", "/panel.html", f"localhost:{self.port}")
        self.assertEqual(resp.headers["X-Frame-Options"], "SAMEORIGIN")
        self.assertNotIn("Python", resp.headers["Server"])
