import os
import unittest
import urllib.error
from unittest import mock

from toolhub import nvidia_translate as nt


class TimeoutSettingsTests(unittest.TestCase):
    def env(self, **values):
        patcher = mock.patch.dict(os.environ, values)
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in ("NVIDIA_TIMEOUT_SECONDS", "NVIDIA_RETRIES"):
            if name not in values:
                os.environ.pop(name, None)

    def test_defaults(self):
        self.env()
        self.assertEqual(nt.request_timeout(), nt.DEFAULT_TIMEOUT_SECONDS)
        self.assertEqual(nt.default_retries(), nt.DEFAULT_RETRIES)

    def test_timeout_comes_from_the_environment(self):
        self.env(NVIDIA_TIMEOUT_SECONDS="300")
        self.assertEqual(nt.request_timeout(), 300.0)

    def test_invalid_zero_or_negative_timeout_falls_back_to_default(self):
        for value in ("abc", "", "0", "-5"):
            with self.subTest(value=value):
                self.env(NVIDIA_TIMEOUT_SECONDS=value)
                self.assertEqual(nt.request_timeout(), nt.DEFAULT_TIMEOUT_SECONDS)

    def test_timeout_is_capped(self):
        self.env(NVIDIA_TIMEOUT_SECONDS="99999")
        self.assertEqual(nt.request_timeout(), nt.MAX_TIMEOUT_SECONDS)

    def test_retries_from_the_environment_with_limits(self):
        self.env(NVIDIA_RETRIES="1")
        self.assertEqual(nt.default_retries(), 1)
        self.env(NVIDIA_RETRIES="0")
        self.assertEqual(nt.default_retries(), 0)
        self.env(NVIDIA_RETRIES="99")
        self.assertEqual(nt.default_retries(), nt.MAX_RETRIES)
        self.env(NVIDIA_RETRIES="x")
        self.assertEqual(nt.default_retries(), nt.DEFAULT_RETRIES)

    def test_translator_uses_environment_retries_unless_given(self):
        self.env(NVIDIA_RETRIES="2")
        self.assertEqual(nt.NvidiaTranslator("en", "de", api_key="k").retries, 2)
        self.assertEqual(nt.NvidiaTranslator("en", "de", api_key="k", retries=0).retries, 0)


class PostTests(unittest.TestCase):
    def test_post_waits_for_the_configured_timeout(self):
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.status, response.headers = 200, {}
        response.read.return_value = b"{}"
        with mock.patch.dict(os.environ, {"NVIDIA_TIMEOUT_SECONDS": "45"}), \
                mock.patch.object(nt.urllib.request, "urlopen", return_value=response) as opened:
            status, _, _ = nt._urllib_post("https://exemplo.com", {}, {})
        self.assertEqual(status, 200)
        self.assertEqual(opened.call_args.kwargs["timeout"], 45.0)

    def test_timeouts_and_connection_errors_become_status_zero(self):
        for error in (TimeoutError("timed out"), urllib.error.URLError("sem rede"), ConnectionResetError("reset")):
            with self.subTest(error=type(error).__name__), \
                    mock.patch.object(nt.urllib.request, "urlopen", side_effect=error):
                status, headers, body = nt._urllib_post("https://exemplo.com", {}, {})
            self.assertEqual((status, headers), (0, {}))
            self.assertTrue(body)


class TimeoutFailureTests(unittest.TestCase):
    def test_no_answer_is_retried_then_reports_a_timeout_message(self):
        calls = []

        def silent(url, headers, payload):
            calls.append(1)
            return 0, {}, "timed out"

        translator = nt.NvidiaTranslator("en", "de", api_key="k", post=silent, sleep=lambda s: None, rpm=6000, retries=2)
        with self.assertRaises(nt.TranslationError) as caught:
            translator("Hello")
        self.assertEqual(len(calls), 3)
        self.assertIn("tempo esgotado", str(caught.exception))

    def test_other_failures_keep_their_status_in_the_message(self):
        translator = nt.NvidiaTranslator("en", "de", api_key="k", post=lambda u, h, p: (500, {}, "{}"),
                                         sleep=lambda s: None, rpm=6000, retries=0)
        with self.assertRaises(nt.TranslationError) as caught:
            translator("Hello")
        self.assertIn("status 500", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
