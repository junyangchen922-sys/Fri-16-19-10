#!/usr/bin/env python3
"""Limited, non-destructive verification of a Second Story deployment.

Usage:
  python3 deploy/verify.py https://example.org --output /private/evidence.json \
      --accounts /private/accounts.json

The accounts file must contain exactly five different ordinary test users:
  [{"username": "TEST_USER", "password": "SET_PRIVATELY"}, ...]
Create these accounts separately. On Linux use chmod 600 on this file. Do not
commit it, place it in a web directory, or put passwords in command arguments.
MFA-enabled accounts cannot be used by this unattended checker.

Only login/session creation and anonymous CSRF rejection probes use POST.
Authenticated concurrency requests are read-only: no listings, comments or
orders are created or changed. This does NOT test every A3 requirement.

Exit codes: 0 = listed automated checks including five-user reads passed;
1 = an automated check failed/needs review; 2 = invalid input or no accounts.
An exit of 0 is not a claim that the full A3 rubric has been satisfied.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from http.cookiejar import CookieJar
import json
import math
import os
from pathlib import Path
import re
import ssl
import stat
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener


BODY_LIMIT = 2 * 1024 * 1024
MANUAL_CHECKS = [
    "EC2/Linux configuration, budget and security-group restrictions",
    "Nginx, uWSGI and PostgreSQL recovery after a real server reboot",
    "Database runtime role ownership, DDL denial and limited UPDATE/DELETE grants",
    "SSH key-only login, local AWS private-key custody and password-free shell history",
    "Administrator password quality and MFA/recovery workflows",
    "Cross-owner write permissions, uploads, orders, refunds and moderation workflows",
    "XSS/SQL-injection regression tests and full CSRF coverage",
    "Certificate renewal, media persistence and backup restoration",
]
TRACE_MARKERS = (
    b"Traceback (most recent call last)", b"Exception Type:",
    b"Django Version:", b"Technical 500 response",
)
SOURCE_MARKERS = (
    b"DJANGO_SECRET_KEY=", b"DATABASES =", b"from django.core.management",
    b"[core]\n", b"[core]\r\n", b"root:x:0:0:",
)


class VerificationFailure(Exception):
    """A fixed, non-sensitive verification error code."""


class NoRedirect(HTTPRedirectHandler):
    """Never forward authentication data or cookies through a redirect."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass
class Reply:
    status: int | None
    headers: object
    body: bytes
    elapsed_ms: float
    error: str | None = None

    def json(self):
        try:
            return json.loads(self.body)
        except (UnicodeDecodeError, ValueError):
            return None


def validate_base_url(value: str) -> str:
    parsed = urlsplit(value)
    try:
        parsed.port
    except ValueError:
        raise ValueError("The server port is invalid.") from None
    if (
        parsed.scheme != "https" or not parsed.hostname or parsed.username
        or parsed.password or parsed.query or parsed.fragment
        or parsed.path not in ("", "/") or any(c.isspace() for c in value)
    ):
        raise ValueError("Use the HTTPS origin only, e.g. https://example.org.")
    return urlunsplit(("https", parsed.netloc, "", "", ""))


def load_accounts(path: Path) -> list[dict[str, str]]:
    if os.name == "posix":
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError("The accounts file must be a private regular file (chmod 600).")
        if info.st_uid not in (0, os.getuid()):
            raise ValueError("The accounts file must belong to you or root.")
    try:
        accounts = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError("The private accounts file could not be read as JSON.") from None
    if not isinstance(accounts, list) or len(accounts) != 5:
        raise ValueError("Exactly five ordinary test accounts are required.")
    normalized = []
    for account in accounts:
        if not isinstance(account, dict):
            raise ValueError("Each account needs a username and password.")
        username, password = account.get("username"), account.get("password")
        if not isinstance(username, str) or not username.strip() or not isinstance(password, str) or not password:
            raise ValueError("Each account needs a non-empty username and password.")
        normalized.append({"username": username.strip(), "password": password})
    if len({a["username"].casefold() for a in normalized}) != 5:
        raise ValueError("The five accounts must have distinct usernames.")
    return normalized


class Client:
    def __init__(self, base_url: str, timeout: float):
        self.base = base_url
        self.timeout = timeout
        self.cookies = CookieJar()
        # urllib's default HTTPSHandler verifies certificates and hostnames.
        self.opener = build_opener(HTTPCookieProcessor(self.cookies), NoRedirect())

    def request(self, path: str, *, method: str = "GET", data=None, headers=None) -> Reply:
        # Internal callers use fixed paths, not URLs supplied by API responses.
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("Only origin-relative request paths are allowed.")
        return self._request(self.base + path, method=method, data=data, headers=headers)

    def _request(self, url: str, *, method: str = "GET", data=None, headers=None) -> Reply:
        request_headers = {"Accept": "application/json", "User-Agent": "SecondStory-A3Verifier/1.0"}
        if headers:
            request_headers.update(headers)
        raw = None
        if data is not None:
            raw = json.dumps(data).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
        request = Request(url, data=raw, headers=request_headers, method=method)
        started = time.perf_counter()
        try:
            try:
                response = self.opener.open(request, timeout=self.timeout)
            except HTTPError as exc:
                response = exc
            with response:
                body = response.read(BODY_LIMIT + 1)
                if len(body) > BODY_LIMIT:
                    return Reply(response.code, response.headers, b"", elapsed(started), "response_too_large")
                return Reply(response.code, response.headers, body, elapsed(started))
        except (URLError, TimeoutError, OSError, ssl.SSLError):
            # Exception strings and response bodies can contain URLs or secrets.
            return Reply(None, {}, b"", elapsed(started), "connection_or_tls_error")


def elapsed(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)


def check_record(name: str, reply: Reply, ok: bool, *, note: str = "") -> dict:
    trace = any(marker in reply.body for marker in TRACE_MARKERS)
    return {
        "name": name, "result": "pass" if ok and not reply.error and not trace else "fail",
        "http_status": reply.status, "elapsed_ms": reply.elapsed_ms,
        "error": reply.error, "traceback_detected": trace, "note": note,
    }


def private_path_check(path: str, reply: Reply) -> dict:
    disclosed = any(marker in reply.body for marker in SOURCE_MARKERS + TRACE_MARKERS)
    result = check_record("private_path:" + path, reply, reply.status in (403, 404) and not disclosed)
    result["source_marker_detected"] = disclosed
    if reply.status == 200 and not disclosed and not reply.error:
        # A SPA fallback is not evidence of a source leak, nor proof of denial.
        result["result"] = "review"
        result["note"] = "HTTP 200 without a known source marker; inspect routing, do not label this a confirmed disclosure."
    return result


def public_checks(base_url: str, timeout: float) -> list[dict]:
    client = Client(base_url, timeout)
    checks = []
    reply = client.request("/login")
    checks.append(check_record("https_login_page", reply, reply.status == 200 and b"<html" in reply.body.lower()))
    if reply.status == 200:
        assets = sorted(set(re.findall(rb'(?:src|href)=[\"\'](/assets/[^\"\']+\.(?:js|css))[\"\']', reply.body)))
        checks.append({"name": "react_build_assets_present", "result": "pass" if assets else "fail", "asset_count": len(assets)})
        for raw_path in assets[:6]:
            path = raw_path.decode("ascii", errors="strict")
            asset = client.request(path)
            expected = "css" if path.endswith(".css") else "javascript"
            mime = asset.headers.get("Content-Type", "").lower()
            checks.append(check_record("react_asset:" + path, asset, asset.status == 200 and expected in mime))
    style = client.request("/static/admin/css/base.css")
    checks.append(check_record("django_admin_static_css", style, style.status == 200 and "text/css" in style.headers.get("Content-Type", "")))

    parsed = urlsplit(base_url)
    # Production HTTP redirects are checked on port 80; never follow Location.
    http_host = f"[{parsed.hostname}]" if ":" in parsed.hostname else parsed.hostname
    redirect = client._request("http://" + http_host + "/login")
    target = urlsplit(urljoin("http://" + http_host + "/login", redirect.headers.get("Location", "")))
    good_target = target.scheme == "https" and target.netloc == parsed.netloc and target.path == "/login"
    checks.append(check_record("http_redirects_to_same_https_origin", redirect, redirect.status in (301, 302, 307, 308) and good_target))

    anonymous = Client(base_url, timeout)
    me = anonymous.request("/api/v1/auth/me")
    checks.append(check_record("anonymous_identity_denied", me, me.status in (401, 403)))
    invalid = Client(base_url, timeout).request("/api/v1/auth/me", headers={"Cookie": "sessionid=invalid-a3-verification-session"})
    checks.append(check_record("invalid_session_denied", invalid, invalid.status in (401, 403)))
    csrf = Client(base_url, timeout).request("/api/v1/auth/login", method="POST", data={}, headers={"Origin": base_url, "Referer": base_url + "/login"})
    checks.append(check_record("anonymous_login_requires_csrf", csrf, csrf.status == 403))
    for path in ("/.env", "/.git/config", "/backend/manage.py", "/src/config/settings.py"):
        checks.append(private_path_check(path, client.request(path)))
    return checks


def session_cookie_flags(client: Client) -> dict:
    sessions = [cookie for cookie in client.cookies if cookie.name == "sessionid"]
    return {
        "present": bool(sessions),
        "secure": bool(sessions) and all(cookie.secure for cookie in sessions),
        "httponly": bool(sessions) and all(any(k.lower() == "httponly" for k in cookie._rest) for cookie in sessions),
    }


def verify_account(index: int, account: dict, base_url: str, timeout: float, rounds: int, barrier: threading.Barrier) -> dict:
    result = {"participant": index, "checks": [], "requests": [], "error": None, "started_at": None, "finished_at": None}
    client = Client(base_url, timeout)
    try:
        token_reply = client.request("/api/v1/auth/csrf")
        token_data = token_reply.json()
        token = token_data.get("csrfToken") if isinstance(token_data, dict) else None
        if token_reply.status != 200 or not isinstance(token, str) or not token:
            raise VerificationFailure("csrf_bootstrap_failed")
        login = client.request("/api/v1/auth/login", method="POST", data=account,
                               headers={"X-CSRFToken": token, "Origin": base_url, "Referer": base_url + "/login"})
        login_data = login.json()
        if isinstance(login_data, dict) and login_data.get("mfa_required"):
            raise VerificationFailure("mfa_enabled_account_requires_manual_login")
        user = login_data.get("user") if isinstance(login_data, dict) else None
        if login.status != 200 or not isinstance(user, dict) or not isinstance(user.get("user_id"), int):
            raise VerificationFailure("login_failed")
        result["_identity"] = user["user_id"]
        if user.get("can_moderate") is not False:
            raise VerificationFailure("use_ordinary_nonmoderator_test_accounts")
        flags = session_cookie_flags(client)
        result["checks"].append({"name": "session_cookie_flags", "result": "pass" if all(flags.values()) else "fail", **flags})
        denied = client.request("/api/v1/management/listings")
        result["checks"].append(check_record("ordinary_user_management_denied", denied, denied.status == 403))
        csrf_denied = client.request("/api/v1/auth/password", method="POST", data={},
                                     headers={"Origin": base_url, "Referer": base_url + "/account/security"})
        result["checks"].append(check_record("authenticated_write_requires_csrf", csrf_denied, csrf_denied.status == 403))
        if any(check["result"] != "pass" for check in result["checks"]):
            raise VerificationFailure("authenticated_security_check_failed")

        # All five sessions are authenticated before the dynamic read phase.
        barrier.wait(timeout=max(timeout * 6, 60))
        result["started_at"] = datetime.now(timezone.utc).isoformat()
        for _ in range(rounds):
            me = client.request("/api/v1/auth/me")
            data = me.json()
            ok = me.status == 200 and isinstance(data, dict) and data.get("user_id") == user["user_id"]
            result["requests"].append(check_record("identity", me, ok))
            listings = client.request("/api/v1/listings?ordering=price&page=1")
            data = listings.json()
            ok = listings.status == 200 and isinstance(data, dict) and isinstance(data.get("results"), list)
            result["requests"].append(check_record("marketplace_sorted", listings, ok))
            if ok and data["results"]:
                listing_id = data["results"][0].get("listing_id")
                if isinstance(listing_id, int) and listing_id > 0:
                    for suffix, name in (("", "listing_detail"), ("/comments", "listing_comments")):
                        response = client.request(f"/api/v1/listings/{listing_id}{suffix}")
                        result["requests"].append(check_record(name, response, response.status == 200 and isinstance(response.json(), dict)))
            saved = client.request("/api/v1/me/favourites")
            data = saved.json()
            result["requests"].append(check_record("saved_listings", saved, saved.status == 200 and isinstance(data, dict) and isinstance(data.get("results"), list)))
        result["finished_at"] = datetime.now(timezone.utc).isoformat()
    except threading.BrokenBarrierError:
        result["error"] = "five_session_start_aborted"
    except VerificationFailure as exc:
        # Only the fixed error codes above are raised inside this function.
        result["error"] = str(exc)
        barrier.abort()
    except Exception:
        result["error"] = "verification_internal_error"
        barrier.abort()
    return result


def concurrency_summary(participants: list[dict]) -> dict:
    requests = [request for participant in participants for request in participant["requests"]]
    durations = sorted(request["elapsed_ms"] for request in requests)
    failed = sum(request["result"] != "pass" for request in requests)
    completed = sum(bool(p["finished_at"]) and not p["error"] for p in participants)
    distinct = len({p["_identity"] for p in participants if "_identity" in p})
    timeline = []
    for participant in participants:
        if participant["started_at"] and participant["finished_at"]:
            timeline.extend(((participant["started_at"], 1), (participant["finished_at"], -1)))
    active = peak = 0
    for _, delta in sorted(timeline):
        active += delta
        peak = max(peak, active)
    ok = len(participants) == completed == distinct == peak == 5 and bool(requests) and failed == 0
    return {
        "result": "pass" if ok else "fail", "sessions_requested": len(participants),
        "sessions_completed": completed, "distinct_authenticated_users": distinct,
        "overlapping_read_sessions": peak, "authenticated_read_requests": len(requests),
        "failed_read_requests": failed,
        "p95_response_ms": durations[max(0, math.ceil(len(durations) * .95) - 1)] if durations else None,
        "max_response_ms": max(durations) if durations else None,
        "scope": "Five independent sessions start together and perform dynamic read requests. Write workflows and five-human UI use still need separate tests.",
        "participants": [{key: value for key, value in p.items() if key != "_identity"} for p in participants],
    }


def run_verification(base_url: str, accounts: list[dict] | None, *, timeout: float, rounds: int) -> dict:
    started_at = datetime.now(timezone.utc).isoformat()
    checks = public_checks(base_url, timeout)
    report = {
        "schema_version": 1, "started_at": started_at,
        "base_url": base_url, "public_checks": checks,
        "five_user_test": {"result": "not_run", "reason": "Five private test accounts were not supplied."},
        "manual_checks_still_required": MANUAL_CHECKS,
        "full_a3_compliance_verified": False,
    }
    if accounts:
        barrier = threading.Barrier(5)
        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = [pool.submit(verify_account, i + 1, account, base_url, timeout, rounds, barrier) for i, account in enumerate(accounts)]
            report["five_user_test"] = concurrency_summary([future.result() for future in futures])
    report["automated_scope_passed"] = (
        all(check["result"] == "pass" for check in checks)
        and report["five_user_test"]["result"] == "pass"
    )
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("base_url", help="HTTPS origin, without a path")
    parser.add_argument("--accounts", type=Path, help="Private JSON file with exactly five ordinary test accounts")
    parser.add_argument("--output", type=Path, required=True, help="Destination for the credential-free JSON evidence")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=15)
    args = parser.parse_args(argv)
    try:
        base_url = validate_base_url(args.base_url)
        if not 1 <= args.rounds <= 20 or not 1 <= args.timeout <= 120:
            raise ValueError("Use 1-20 rounds and a timeout of 1-120 seconds.")
        if args.accounts and args.accounts.resolve() == args.output.resolve():
            raise ValueError("The report must not overwrite the private accounts file.")
        accounts = load_accounts(args.accounts) if args.accounts else None
    except (ValueError, OSError) as exc:
        # OSError paths may contain identifying information, not secret contents.
        parser.error(str(exc) if isinstance(exc, ValueError) else "Could not access a required local file.")
    report = run_verification(base_url, accounts, timeout=args.timeout, rounds=args.rounds)
    report["verifier_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if os.name == "posix":
        args.output.chmod(0o600)
    print(json.dumps({"automated_scope_passed": report["automated_scope_passed"],
                      "five_user_test": report["five_user_test"]["result"],
                      "full_a3_compliance_verified": False}))
    if not accounts:
        return 2
    return 0 if report["automated_scope_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
