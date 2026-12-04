"""Run with: python -m unittest discover -s deploy/tests -p test_verify.py."""

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location("a3_verify", Path(__file__).resolve().parents[1] / "verify.py")
verify = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = verify
SPEC.loader.exec_module(verify)


class VerificationTests(unittest.TestCase):
    def test_only_https_origin_is_accepted(self):
        self.assertEqual(verify.validate_base_url("https://example.org/"), "https://example.org")
        for value in ("http://example.org", "https://user:secret@example.org", "https://example.org/api", "https://example.org?secret=x", "https://example.org:bad", "https://example.org/#secret"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                verify.validate_base_url(value)

    def test_private_account_file_requires_five_distinct_accounts(self):
        accounts = [{"username": f"user{i}", "password": "private-test-password"} for i in range(5)]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "accounts.json"
            path.write_text(json.dumps(accounts), encoding="utf-8")
            path.chmod(0o600)
            self.assertEqual(len(verify.load_accounts(path)), 5)
            accounts[4]["username"] = " USER0 "
            path.write_text(json.dumps(accounts), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "distinct"):
                verify.load_accounts(path)

    def test_spa_fallback_is_review_not_confirmed_source_disclosure(self):
        fallback = verify.Reply(200, {}, b"<html><div id='root'></div></html>", 2)
        result = verify.private_path_check("/.env", fallback)
        self.assertEqual(result["result"], "review")
        self.assertFalse(result["source_marker_detected"])

    def test_source_disclosure_fails_without_recording_contents(self):
        response = verify.Reply(200, {}, b"DJANGO_SECRET_KEY=do-not-print-this", 2)
        result = verify.private_path_check("/.env", response)
        self.assertEqual(result["result"], "fail")
        self.assertTrue(result["source_marker_detected"])
        self.assertNotIn("do-not-print-this", json.dumps(result))

    def test_traceback_is_never_counted_as_pass(self):
        response = verify.Reply(200, {}, b"Traceback (most recent call last)", 2)
        self.assertEqual(verify.check_record("test", response, True)["result"], "fail")

    def test_no_accounts_cannot_pass_or_claim_full_a3(self):
        with patch.object(verify, "public_checks", return_value=[{"result": "pass"}]):
            report = verify.run_verification("https://example.org", None, timeout=2, rounds=1)
        self.assertFalse(report["automated_scope_passed"])
        self.assertFalse(report["full_a3_compliance_verified"])
        self.assertEqual(report["five_user_test"]["result"], "not_run")
        self.assertTrue(report["manual_checks_still_required"])

    def participants(self):
        return [
            {"participant": i + 1, "_identity": i + 1, "checks": [],
             "requests": [{"result": "pass", "elapsed_ms": 5.0}], "error": None,
             "started_at": f"2026-11-03T10:00:0{i}+00:00", "finished_at": "2026-11-03T10:00:10+00:00"}
            for i in range(5)
        ]

    def test_five_unique_overlapping_sessions_pass(self):
        result = verify.concurrency_summary(self.participants())
        self.assertEqual(result["result"], "pass")
        self.assertEqual(result["distinct_authenticated_users"], 5)
        self.assertEqual(result["overlapping_read_sessions"], 5)
        self.assertNotIn("_identity", json.dumps(result))

    def test_aliases_to_same_real_account_cannot_pass(self):
        participants = self.participants()
        participants[-1]["_identity"] = 1
        result = verify.concurrency_summary(participants)
        self.assertEqual(result["result"], "fail")
        self.assertEqual(result["distinct_authenticated_users"], 4)

    def test_sequential_sessions_cannot_pass_concurrency(self):
        participants = self.participants()
        for i, participant in enumerate(participants):
            participant["started_at"] = f"2026-11-03T10:0{i}:00+00:00"
            participant["finished_at"] = f"2026-11-03T10:0{i}:10+00:00"
        self.assertEqual(verify.concurrency_summary(participants)["result"], "fail")

    def test_request_failure_prevents_concurrency_pass(self):
        participants = self.participants()
        participants[2]["requests"][0]["result"] = "fail"
        self.assertEqual(verify.concurrency_summary(participants)["result"], "fail")

    def test_unexpected_exceptions_are_redacted_and_abort_barrier(self):
        barrier = threading.Barrier(5)
        with patch.object(verify.Client, "request", side_effect=ValueError("secret-from-response")):
            result = verify.verify_account(1, {"username": "private-name", "password": "private-password"}, "https://example.org", 2, 1, barrier)
        self.assertEqual(result["error"], "verification_internal_error")
        self.assertTrue(barrier.broken)
        for secret in ("secret-from-response", "private-name", "private-password"):
            self.assertNotIn(secret, json.dumps(result))

    def test_redirect_is_recorded_but_never_followed(self):
        visits = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                visits.append(self.path)
                self.send_response(302)
                self.send_header("Location", "/should-not-be-visited")
                self.end_headers()

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            client = verify.Client("https://example.org", 2)
            result = client._request(f"http://127.0.0.1:{server.server_port}/original")
            self.assertEqual(result.status, 302)
            self.assertEqual(visits, ["/original"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
