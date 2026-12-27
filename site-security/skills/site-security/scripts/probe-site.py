#!/usr/bin/env python3
"""Non-destructive checks against a LIVE site the user owns (site-security checks 4, 8, 12-15, 20, 23).

    python3 probe-site.py https://example.com
    python3 probe-site.py https://example.com --admin-paths "/admin /api/admin/users"
    python3 probe-site.py https://example.com --rate https://example.com/api/login --email test@example.com
            [--form] [--email-field email] [--password-field password] [--attempts 7]

Default run: about 30 GET requests, one per check, nothing is changed.
--rate sends N wrong-password POSTs (default 7) for a TEST account and will lock it temporarily.
Only run it with the user's go-ahead, on their own site.
Standard library only. Exit code 1 if anything failed.
"""
import json
import secrets
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "site-security-probe/1.0 (owner-authorized check)"
TIMEOUT = 15
EVIL = "https://evil.example"

results = []  # (status, check_no, text)


def report(status, check, text):
    results.append((status, check, text))
    icon = {"ok": "✅", "warn": "⚠️ ", "fail": "❌", "info": "ℹ️ "}[status]
    print(f"{icon} [{check}] {text}")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_no_redirect = urllib.request.build_opener(NoRedirect)
_follow = urllib.request.build_opener()


def fetch(url, method="GET", headers=None, data=None, follow=False, max_body=200_000):
    """Return (status, headers(list of (k, v)), body bytes, final_url) or (None, [], b"", error)."""
    h = {"User-Agent": UA, "Accept": "*/*"}
    h.update(headers or {})
    req = urllib.request.Request(url, method=method, headers=h, data=data)
    opener = _follow if follow else _no_redirect
    try:
        resp = opener.open(req, timeout=TIMEOUT)
        return resp.status, resp.getheaders(), resp.read(max_body), resp.geturl()
    except urllib.error.HTTPError as e:
        try:
            body = e.read(max_body)
        except Exception:
            body = b""
        return e.code, list(e.headers.items()) if e.headers else [], body, url
    except (urllib.error.URLError, ssl.SSLError, TimeoutError, ConnectionError, OSError) as e:
        return None, [], b"", str(getattr(e, "reason", e))


def hget(headers, name):
    name = name.lower()
    return [v for k, v in headers if k.lower() == name]


def check_https(base):
    u = urllib.parse.urlsplit(base)
    if u.scheme != "https":
        report("fail", 4, f"Base URL is not HTTPS: {base}")
    netloc = u.hostname if u.scheme == "https" else u.netloc  # plain HTTP lives on port 80, not the HTTPS port
    http_url = urllib.parse.urlunsplit(("http", netloc, "/", "", ""))
    st, hd, _, err = fetch(http_url)
    loc = (hget(hd, "location") or [""])[0]
    if st is None:
        report("info", 4, f"{http_url} not reachable: {err} — fine if the host only listens on HTTPS")
    elif st in (301, 302, 307, 308) and loc.startswith("https://"):
        report("ok" if st in (301, 308) else "warn", 4,
               f"HTTP → HTTPS redirect ({st} → {loc})" + ("" if st in (301, 308) else " — use a permanent 301/308"))
    else:
        report("fail", 4, f"HTTP is served without redirect to HTTPS (status {st}, location {loc or '-'})")


def check_headers(base):
    st, hd, body, final = fetch(base, follow=True)
    if st is None:
        report("fail", 14, f"Site not reachable: {final}")
        return None
    report("info", 14, f"GET {base} → {st} (final URL {final})")
    hsts = hget(hd, "strict-transport-security")
    if not hsts:
        report("fail", 4, "No Strict-Transport-Security (HSTS) header")
    else:
        try:
            age = int([p.split("=")[1] for p in hsts[0].replace(" ", "").split(";") if p.lower().startswith("max-age=")][0])
        except Exception:
            age = 0
        report("ok" if age >= 15552000 else "warn", 4, f"HSTS: {hsts[0]}" + ("" if age >= 15552000 else " — raise max-age to ≥ 6 months once stable"))
    csp = hget(hd, "content-security-policy")
    csp_ro = hget(hd, "content-security-policy-report-only")
    if csp:
        weak = [w for w in ("'unsafe-eval'", "script-src *", "default-src *") if w in csp[0]]
        report("warn" if weak else "ok", 14, "Content-Security-Policy present" + (f" but weak: {', '.join(weak)}" if weak else ""))
    elif csp_ro:
        report("warn", 14, "CSP only in Report-Only mode — switch to enforcing once clean")
    else:
        report("fail", 14, "No Content-Security-Policy header")
    xfo = hget(hd, "x-frame-options")
    fa = csp and "frame-ancestors" in csp[0]
    report("ok" if xfo or fa else "fail", 14,
           f"Clickjacking: X-Frame-Options={xfo[0] if xfo else '-'}, CSP frame-ancestors={'yes' if fa else 'no'}")
    xcto = hget(hd, "x-content-type-options")
    report("ok" if xcto and xcto[0].lower() == "nosniff" else "fail", 14, f"X-Content-Type-Options: {xcto[0] if xcto else 'missing'}")
    rp = hget(hd, "referrer-policy")
    report("ok" if rp and rp[0].lower() not in ("unsafe-url", "no-referrer-when-downgrade") else "warn", 14,
           f"Referrer-Policy: {rp[0] if rp else 'missing'}")
    for name in ("x-powered-by", "server"):
        v = hget(hd, name)
        if v and any(ch.isdigit() for ch in v[0]):
            report("warn", 20, f"{name} reveals software version: {v[0]}")
        elif name == "x-powered-by" and v:
            report("warn", 20, f"X-Powered-By header present: {v[0]} — remove it")
    check_cookies(hd)
    return body


def check_cookies(hd):
    cookies = hget(hd, "set-cookie")
    if not cookies:
        report("info", 15, "No cookies set on the home page (log in and check the session cookie in DevTools too)")
        return
    for c in cookies:
        name = c.split("=", 1)[0].strip()
        low = c.lower()
        flags = {"HttpOnly": "httponly" in low, "Secure": "secure" in low, "SameSite": "samesite" in low}
        missing = [k for k, v in flags.items() if not v]
        sessionish = any(s in name.lower() for s in ("sess", "sid", "auth", "token", "jwt", "sb-", "login", "user"))
        if not missing:
            report("ok", 15, f"Cookie {name}: HttpOnly, Secure, SameSite")
        else:
            report("fail" if sessionish else "warn", 15, f"Cookie {name}: missing {', '.join(missing)}")


def check_cors(base):
    paths = ["/", "/api", "/api/"]
    for p in paths:
        url = urllib.parse.urljoin(base, p)
        st, hd, _, _ = fetch(url, headers={"Origin": EVIL})
        if st is None:
            continue
        acao = (hget(hd, "access-control-allow-origin") or [""])[0]
        acac = (hget(hd, "access-control-allow-credentials") or [""])[0].lower() == "true"
        if acao == EVIL:
            report("fail", 13, f"{p}: CORS reflects any Origin ({acao})" + (" WITH credentials" if acac else ""))
        elif acao == "*":
            report("fail" if acac else "warn", 13, f"{p}: Access-Control-Allow-Origin: *" + (" with credentials" if acac else ""))
        elif acao:
            report("ok", 13, f"{p}: CORS allows only {acao}")
        else:
            report("ok", 13, f"{p}: no CORS header for a foreign Origin")


SENSITIVE = {
    "/.env": [b"="], "/.env.local": [b"="], "/.env.production": [b"="], "/.env.development": [b"="],
    "/.git/HEAD": [b"ref:"], "/.git/config": [b"[core]"],
    "/.DS_Store": [b"Bud1"], "/backup.zip": [b"PK\x03\x04"], "/backup.tar.gz": [b"\x1f\x8b"],
    "/backup.sql": [b"CREATE TABLE", b"INSERT INTO"], "/dump.sql": [b"CREATE TABLE", b"INSERT INTO"],
    "/database.sql": [b"CREATE TABLE", b"INSERT INTO"],
    "/db.sqlite": [b"SQLite format 3"], "/database.sqlite": [b"SQLite format 3"], "/db.sqlite3": [b"SQLite format 3"],
    "/wp-config.php.bak": [b"DB_PASSWORD"], "/config.php.bak": [b"<?php"],
    "/phpinfo.php": [b"phpinfo()", b"PHP Version"], "/.vscode/settings.json": [b"{"],
    "/docker-compose.yml": [b"services:"], "/.npmrc": [b"_authToken", b"registry"],
    "/config.json": [b"{"], "/composer.json": [b"\"require\""], "/package.json": [b"\"dependencies\""],
}


def looks_html(body):
    head = body[:500].lower()
    return b"<!doctype html" in head or b"<html" in head


def fallback(base):
    """What does a random path return? (SPAs answer 200 with index.html for everything)"""
    rnd = f"/{secrets.token_hex(8)}-does-not-exist"
    st, _, body, _ = fetch(urllib.parse.urljoin(base, rnd))
    return rnd, st, body


def check_files(base, fb):
    rnd, b_st, b_body = fb
    exposed = 0
    for path, sigs in SENSITIVE.items():
        st, hd, body, _ = fetch(urllib.parse.urljoin(base, path), max_body=20_000)
        if st is None or st in (401, 403, 404, 410) or st >= 300 and st < 400:
            continue
        if st == 200:
            same_as_fallback = b_st == 200 and body[:2000] == b_body[:2000]
            sig = any(s in body for s in sigs)
            if sig and not looks_html(body):
                exposed += 1
                sev = "warn" if path in ("/package.json", "/composer.json", "/config.json", "/docker-compose.yml") else "fail"
                report(sev, 23, f"{path} is publicly readable ({len(body)} bytes)")
            elif not same_as_fallback and not looks_html(body):
                report("warn", 23, f"{path} returns 200 with non-HTML content — open it and check")
        elif st >= 500:
            report("warn", 23, f"{path} → {st}")
    if not exposed:
        report("ok", 23, f"No sensitive file exposed ({len(SENSITIVE)} paths checked)")
    if b_st == 200:
        report("warn", 23, f"Unknown paths return 200 (SPA fallback) instead of 404 — {rnd}")


LEAKS = [b"Traceback (most recent call last)", b"at Object.<anonymous>", b"node_modules/", b"SQLSTATE",
         b"ORA-0", b"syntax error at or near", b"Stack trace", b"Whoops!", b"DEBUG = True",
         b"Exception Value:", b"/home/", b"/var/www/", b"C:\\\\", b"PDOException", b"\"stack\":",
         b"You're seeing this error because you have DEBUG = True", b"Werkzeug Debugger"]


def check_errors(base):
    tok = secrets.token_hex(6)
    probes = [f"/{tok}-missing", f"/api/{tok}-missing", f"/api/{tok}?id=%27"]
    leaked = False
    for p in probes:
        st, _, body, _ = fetch(urllib.parse.urljoin(base, p))
        hits = [l.decode(errors="replace") for l in LEAKS if l in body]
        if hits:
            leaked = True
            report("fail", 20, f"{p} → {st}: error page leaks internals ({', '.join(hits[:3])})")
    st, _, body, _ = fetch(urllib.parse.urljoin(base, f"/api/{tok}"), method="POST",
                           headers={"Content-Type": "application/json"}, data=b"{not json")
    hits = [l.decode(errors="replace") for l in LEAKS if l in body]
    if hits:
        leaked = True
        report("fail", 20, f"Malformed JSON → {st}: leaks internals ({', '.join(hits[:3])})")
    if not leaked:
        report("ok", 20, "Error pages show no stack traces, paths or SQL errors")
    sm_st, _, sm_body, _ = fetch(urllib.parse.urljoin(base, "/_next/static/chunks/main.js.map"), max_body=200)
    if sm_st == 200 and b"\"sources\"" in sm_body:
        report("warn", 20, "Public source maps found (/_next/static/chunks/main.js.map)")


def check_admin(base, paths, fb):
    _, b_st, b_body = fb
    for p in paths:
        url = urllib.parse.urljoin(base, p)
        st, hd, body, _ = fetch(url)
        loc = (hget(hd, "location") or [""])[0]
        if st is None:
            report("info", 8, f"{p}: not reachable")
        elif st in (401, 403, 404):
            report("ok", 8, f"{p} without login → {st}")
        elif 300 <= st < 400:
            ok = any(w in loc.lower() for w in ("login", "signin", "sign-in", "auth"))
            report("ok" if ok else "warn", 8, f"{p} without login → {st} redirect to {loc or '-'}")
        elif st == 200 and b_st == 200 and body[:2000] == b_body[:2000]:
            report("warn", 8, f"{p} without login → 200 with the same app shell as any URL (SPA). "
                              "The page itself proves nothing: test the admin API calls behind it")
        elif st == 200:
            text = body.lower()
            if any(w in text for w in (b"type=\"password\"", b"type='password'", b"sign in", b"log in", b"login")):
                report("warn", 8, f"{p} without login → 200 with a login form. Fine if the page itself is protected server-side; check the data APIs too")
            else:
                report("fail", 8, f"{p} without login → 200 — open it and check: admin content may be public")
        else:
            report("info", 8, f"{p} → {st}")
    report("info", 8, "Also test each admin path with a NORMAL test account's session cookie: it must get 403")


def check_rate(login_url, email, form, efield, pfield, attempts):
    print(f"\n--- Rate limit test: {attempts} wrong-password logins for {email} on {login_url} ---")
    statuses = []
    for i in range(attempts):
        pw = "wrong-" + secrets.token_hex(6)
        if form:
            data = urllib.parse.urlencode({efield: email, pfield: pw}).encode()
            ctype = "application/x-www-form-urlencoded"
        else:
            data = json.dumps({efield: email, pfield: pw}).encode()
            ctype = "application/json"
        st, hd, body, _ = fetch(login_url, method="POST", headers={"Content-Type": ctype}, data=data)
        statuses.append(st)
        low = body.lower()
        if st in (429, 423) or b"too many" in low or b"rate limit" in low:
            retry = (hget(hd, "retry-after") or ["-"])[0]
            report("ok", 12, f"Blocked after {i + 1} attempts (status {st}, Retry-After {retry})")
            return
        time.sleep(1)
    report("fail", 12, f"No block after {attempts} wrong passwords (statuses: {statuses})")


def main():
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    base = argv[0].rstrip("/") + "/"
    opts = {}
    i = 1
    while i < len(argv):
        a = argv[i]
        if a in ("--admin-paths", "--rate", "--email", "--email-field", "--password-field", "--attempts"):
            opts[a] = argv[i + 1]
            i += 2
        elif a == "--form":
            opts[a] = True
            i += 1
        else:
            print(f"unknown option {a}", file=sys.stderr)
            return 2
    print(f"# Live probe: {base}\n(owner-authorized, non-destructive)\n")
    check_https(base)
    if check_headers(base) is None:
        return 1
    check_cors(base)
    fb = fallback(base)
    check_files(base, fb)
    check_errors(base)
    admin = (opts.get("--admin-paths") or "/admin /dashboard /api/admin /wp-admin/").split()
    check_admin(base, admin, fb)
    if "--rate" in opts:
        if "--email" not in opts:
            print("--rate needs --email <test account>", file=sys.stderr)
            return 2
        check_rate(opts["--rate"], opts["--email"], opts.get("--form", False),
                   opts.get("--email-field", "email"), opts.get("--password-field", "password"),
                   min(int(opts.get("--attempts", 7)), 10))
    fails = sum(1 for s, _, _ in results if s == "fail")
    warns = sum(1 for s, _, _ in results if s == "warn")
    print(f"\nSummary: {fails} failed, {warns} warnings, {sum(1 for s, _, _ in results if s == 'ok')} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
