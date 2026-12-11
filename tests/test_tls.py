import importlib
import sys
import unittest
from unittest import mock

from ajolomonitor import config, tls


class CertificatesTest(unittest.TestCase):
    """The executable's own OpenSSL looks for certificates where the build machine keeps
    them; elsewhere (Fedora, macOS) it must be pointed at the system's list."""

    def test_uses_the_systems_list(self):
        found = {}
        with mock.patch.object(sys, "platform", "linux"), \
                mock.patch.dict(tls.os.environ, {}, clear=True), \
                mock.patch.object(tls.os.path, "isfile", lambda path: path == "/etc/pki/tls/certs/ca-bundle.crt"), \
                mock.patch.object(tls.ssl, "create_default_context",
                                  side_effect=lambda **kw: found.update(kw) or "context"):
            self.assertEqual(tls.ssl_context(), "context")
        self.assertEqual(found, {"cafile": "/etc/pki/tls/certs/ca-bundle.crt"})

    def test_windows_and_ssl_cert_file_keep_the_default(self):
        for platform, env in (("win32", {}), ("linux", {"SSL_CERT_FILE": "/my/certs.pem"})):
            with mock.patch.object(sys, "platform", platform), \
                    mock.patch.dict(tls.os.environ, env, clear=True), \
                    mock.patch.object(tls.ssl, "create_default_context") as create:
                tls.ssl_context()
            create.assert_called_once_with()


class NoUpdaterTest(unittest.TestCase):
    """AJOLOCODE fork (audit 2026-12-11): no updater from the original repo, no setting for it."""

    def test_updater_is_gone(self):
        with self.assertRaises(ImportError):
            importlib.import_module("ajolomonitor.update")
        self.assertNotIn("update_check", config.DEFAULTS)
        self.assertNotIn("update_check", config.clean({"update_check": True}))
