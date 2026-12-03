from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from policy import allowed, Recovery


class PolicyTests(unittest.TestCase):
    def test_recovery_deadlines_and_limit(self):
        r = Recovery()
        for delay in (10, 20, 40, 80, 120):
            r.fail(100)
            self.assertEqual(r.retry_at, 100 + delay)
            self.assertFalse(r.due(99 + delay))
            self.assertTrue(r.due(100 + delay))
            r.loading(100 + delay)
            self.assertFalse(r.due(1000))
        r.fail(1000)
        self.assertEqual(r.attempts, 5)
        self.assertIsNone(r.retry_at)
        r.manual(1000)
        self.assertEqual(r.attempts, 0)
        r.fail(1000, False)
        self.assertIsNone(r.retry_at)
        r.loaded()
        self.assertEqual(r.attempts, 0)
        self.assertEqual(r.status, "Página carregada")
        self.assertEqual(r.failures, 7)

    def test_disabling_stops_pending_retry(self):
        r = Recovery()
        r.fail(0)
        r.enabled = False
        self.assertFalse(r.due(1000))
        r.fail(1000)
        self.assertIsNone(r.retry_at)

    def test_https_idles(self):
        for url in (
            "https://poke.sigmaproject.online/",
            "https://sigmaproject.online/play",
            "https://www.sigmaproject.online:443/",
            "https://other-idle.example:8443/play",
        ):
            with self.subTest(url=url):
                self.assertTrue(allowed(url))
        for url in (
            "http://poke.sigmaproject.online/",
            "javascript:alert(1)",
            "file:///etc/passwd",
            "https://u@poke.sigmaproject.online",
            "https://@idle.example",
            "https://idle.example:65536",
            "https://bad host.example",
            "https://poke.sigmaproject.online:bad/",
            "http://127.0.0.1:5555/",
        ):
            with self.subTest(url=url):
                self.assertFalse(allowed(url))

    def test_fixture_exception_is_exact_and_opt_in(self):
        origin = "http://127.0.0.1:5555/"
        self.assertTrue(allowed(origin + "fixture", origin))
        self.assertFalse(allowed("http://127.0.0.1:5556/", origin))
        self.assertFalse(allowed("http://localhost:5555/", origin))
        self.assertFalse(allowed("http://evil.test/", "http://evil.test/"))
