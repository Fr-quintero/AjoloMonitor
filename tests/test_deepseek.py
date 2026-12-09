"""DeepSeek balance source and the .env reader (AJOLOCODE fork). No network: fake fetches."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from ajolomonitor import envfile
from ajolomonitor.deepseek import URL, DeepSeekSource, is_low, parse_balance

DOC_EXAMPLE = {"is_available": True, "balance_infos": [
    {"currency": "CNY", "total_balance": "110.00", "granted_balance": "10.00", "topped_up_balance": "100.00"}]}


def body(data: object) -> bytes:
    return json.dumps(data).encode()


class ParseTest(unittest.TestCase):
    def test_documented_response(self):
        available, balances = parse_balance(body(DOC_EXAMPLE))
        self.assertTrue(available)
        self.assertEqual(balances, [{"currency": "CNY", "total": 110.0, "granted": 10.0, "topped_up": 100.0}])

    def test_malformed_entries_are_skipped(self):
        available, balances = parse_balance(body({"balance_infos": [
            "x", {"currency": "USD"}, {"currency": "USD", "total_balance": "abc"},
            {"currency": "usd", "total_balance": "4.5"}]}))
        self.assertIsNone(available)
        self.assertEqual(balances, [{"currency": "USD", "total": 4.5, "granted": None, "topped_up": None}])

    def test_not_an_object(self):
        with self.assertRaises(ValueError):
            parse_balance(b"[]")

    def test_low(self):
        self.assertTrue(is_low([{"currency": "USD", "total": 4.99}], True))
        self.assertFalse(is_low([{"currency": "USD", "total": 5.0}], True))
        self.assertTrue(is_low([{"currency": "CNY", "total": 20.0}], True))
        self.assertFalse(is_low([{"currency": "CNY", "total": 110.0}], True))
        self.assertTrue(is_low([{"currency": "CNY", "total": 110.0}], False))  # DeepSeek says it can't pay


class SourceTest(unittest.TestCase):
    def source(self, fetch, key="sk-test"):
        return DeepSeekSource(fetch=fetch, key=lambda: key, background=False)

    def test_no_key_makes_no_request(self):
        fetch = mock.Mock()
        src = self.source(fetch, key=None)
        src.refresh()
        fetch.assert_not_called()
        self.assertEqual(src.read()["state"], "no_key")

    def test_ok_sends_the_key(self):
        fetch = mock.Mock(return_value=body(DOC_EXAMPLE))
        src = self.source(fetch)
        src.refresh()
        fetch.assert_called_once_with(URL, "sk-test")
        out = src.read()
        self.assertEqual(out["state"], "ok")
        self.assertEqual(out["balances"][0]["total"], 110.0)
        self.assertFalse(out["low"])
        self.assertIsNotNone(out["updated_at"])

    def test_offline_keeps_the_last_balance(self):
        fetch = mock.Mock(return_value=body(DOC_EXAMPLE))
        src = self.source(fetch)
        src.refresh()
        first = src.read()["updated_at"]
        fetch.side_effect = urllib.error.URLError("no network")
        src.refresh()
        out = src.read()
        self.assertEqual(out["state"], "offline")
        self.assertEqual(out["balances"][0]["total"], 110.0)
        self.assertEqual(out["updated_at"], first)

    def test_rejected_key_and_server_errors(self):
        for code, state in ((401, "bad_key"), (500, "error")):
            err = urllib.error.HTTPError(URL, code, "x", {}, io.BytesIO(b""))  # type: ignore[arg-type]
            src = self.source(mock.Mock(side_effect=err))
            src.refresh()
            self.assertEqual(src.read()["state"], state)

    def test_garbage_response(self):
        src = self.source(mock.Mock(return_value=b"<html>"))
        src.refresh()
        self.assertEqual(src.read()["state"], "error")

    def test_read_never_fetches(self):
        fetch = mock.Mock()
        src = self.source(fetch)
        for _ in range(5):
            src.read()
        fetch.assert_not_called()
        self.assertEqual(src.read()["state"], "loading")


class EnvFileTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(envfile.parse('# c\n\nexport A=1\nB = "two words"\nC=\'x\'\nbad line\n=v\n'),
                         {"A": "1", "B": "two words", "C": "x"})

    def test_environment_first_then_files_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp, "a.env"), Path(tmp, "b.env")
            first.write_text("K=\n", encoding="utf-8")  # empty counts as missing
            second.write_text("K=from-file\n", encoding="utf-8")
            missing = Path(tmp, "none.env")
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("K", None)
                self.assertEqual(envfile.get("K", [missing, first, second]), "from-file")
                os.environ["K"] = "from-env"
                self.assertEqual(envfile.get("K", [second]), "from-env")
            self.assertIsNone(envfile.get("NOPE_AJOLOMONITOR", [first]))


if __name__ == "__main__":
    unittest.main()
