#!/usr/bin/env python3
"""Find hard-coded secrets in a project, and optionally in its whole Git history.

    python3 scan-secrets.py <project-dir>              # current files only
    python3 scan-secrets.py <project-dir> --history    # + every commit on every branch
    python3 scan-secrets.py <project-dir> --json       # machine-readable

Checks (site-security checks 2, 11, 24):
  * known key formats (Stripe, AWS, OpenAI, Anthropic, GitHub, Google, Slack, private keys,
    Supabase service_role JWTs, database URLs with a password) and generic `secret = "..."`
  * .env files tracked by Git
  * secret-looking variables with a browser-exposed prefix (NEXT_PUBLIC_, VITE_, ...)

Never prints a full secret: only its first 4 characters. Read-only. Exit code 1 if anything is found.
Standard library only.
"""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", ".next", ".nuxt", ".svelte-kit",
             ".output", ".venv", "venv", "env", "__pycache__", ".turbo", ".cache", "coverage",
             ".vercel", ".netlify", "target", ".idea"}
MAX_FILE = 2_000_000

# (name, severity, regex). The first group, if any, is the secret value; otherwise the whole match.
PATTERNS = [
    ("Private key", "critical", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?-----")),
    ("AWS access key", "critical", re.compile(r"\b((?:AKIA|ASIA)[0-9A-Z]{16})\b")),
    ("Stripe secret key", "critical", re.compile(r"\b((?:sk|rk)_live_[0-9A-Za-z]{20,})")),
    ("Stripe test key", "medium", re.compile(r"\b((?:sk|rk)_test_[0-9A-Za-z]{20,})")),
    ("Stripe webhook secret", "critical", re.compile(r"\b(whsec_[0-9A-Za-z]{20,})")),
    ("Anthropic API key", "critical", re.compile(r"\b(sk-ant-[A-Za-z0-9_\-]{20,})")),
    ("OpenAI API key", "critical", re.compile(r"\b(sk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{20,}T3BlbkFJ[A-Za-z0-9_\-]{20,}|sk-proj-[A-Za-z0-9_\-]{40,}|sk-[A-Za-z0-9]{48})\b")),
    ("GitHub token", "critical", re.compile(r"\b((?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,})")),
    ("Google API key", "high", re.compile(r"\b(AIza[0-9A-Za-z_\-]{35})")),
    ("Slack token", "critical", re.compile(r"\b(xox[abposr]-\d{6,}-[0-9A-Za-z\-]{10,})")),
    ("Slack webhook", "high", re.compile(r"(https://hooks\.slack\.com/services/[A-Za-z0-9/]{20,})")),
    ("SendGrid key", "critical", re.compile(r"\b(SG\.[A-Za-z0-9_\-]{22}\.[A-Za-z0-9_\-]{43})")),
    ("Twilio key", "high", re.compile(r"\b(SK[0-9a-f]{32})\b")),
    ("Resend key", "high", re.compile(r"\b(re_[A-Za-z0-9]{8}_[A-Za-z0-9]{20,})")),
    ("Database URL with password", "critical",
     re.compile(r"\b((?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|redis|rediss|amqps?)://[^:\s/'\"]+:[^@\s'\"]{3,}@[^\s'\"]+)")),
    ("JWT", "check", re.compile(r"\b(eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,})")),
]
GENERIC = re.compile(
    r"""(?i)\b([A-Za-z0-9_]*(?:api[_\-]?key|secret|passw(?:or)?d|pwd|token|auth[_\-]?key|private[_\-]?key|access[_\-]?key)[A-Za-z0-9_]*)"""
    r"""["']?\s*[:=]\s*["']([^"'\s]{8,})["']""")
PLACEHOLDER = re.compile(
    r"(?i)(your|example|sample|changeme|change_me|placeholder|dummy|xxxx|\*\*\*|<|>|\$\{|\{\{|process\.env|os\.environ|"
    r"getenv|env\(|import\.meta|todo|replace|insert|redacted|password123|^test|^fake|^none$|^null$|^true$|^false$|"
    r"fixture|not[-_]?real|mock|dummy|existing|\.\.\.|…)")
# generic hits: variable names that hold names/paths/URLs, and values that are not secret-shaped
NOT_SECRET_VAR = re.compile(r"(?i)(uri|url|path|schema|header|env|name|source|field|type|exception|json|css|file|dir|prefix|id|key_?id|length|count)$")
NOT_SECRET_VALUE = re.compile(r"^([A-Z0-9_]+|https?://\S*|--\S*|\.{0,2}/\S*|[A-Za-z]+(-[A-Za-z]+)+|Authorization|Bearer)$")
PUBLIC_PREFIX = re.compile(
    r"\b((?:NEXT_PUBLIC_|VITE_|REACT_APP_|EXPO_PUBLIC_|NUXT_PUBLIC_|GATSBY_|PUBLIC_)[A-Z0-9_]*"
    r"(?:SECRET|SERVICE_ROLE|PRIVATE|PASSWORD|PASSWD|TOKEN|WEBHOOK)[A-Z0-9_]*)")
ENV_FILE = re.compile(r"(^|/)\.env(\.[^/]+)?$")
ENV_OK = re.compile(r"\.(example|sample|template|dist|defaults)$")
SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "check": 3, "low": 4}
CODE_EXT_SKIP = {".md", ".mdx", ".txt", ".rst"}


def mask(value: str) -> str:
    if value.startswith("-----BEGIN"):
        return "-----BEGIN…"
    return f"{value[:4]}… ({len(value)} chars)"


def jwt_role(token: str):
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload))
        return data.get("role") or data.get("type")
    except Exception:
        return None


def scan_line(line: str, path: str):
    """Yield (type, severity, secret) found in one line."""
    seen_spans = []
    for name, sev, rx in PATTERNS:
        for m in rx.finditer(line):
            if any(a <= m.start() < b for a, b in seen_spans):
                continue
            seen_spans.append(m.span())
            value = m.group(1) if m.groups() else m.group(0)
            if name == "Database URL with password":
                pw = value.split("://", 1)[1].split("@", 1)[0].split(":", 1)[1]
                if PLACEHOLDER.search(pw) or pw.lower() in {"password", "pass", "postgres", "root"}:
                    continue
            if name == "JWT":
                role = jwt_role(value)
                if role == "service_role":
                    yield ("Supabase service_role key (JWT)", "critical", value)
                elif role == "anon":
                    continue  # public by design
                else:
                    yield (f"JWT (role={role or '?'}) — check if it is secret", "check", value)
                continue
            yield (name, sev, value)
    if Path(path).suffix.lower() in CODE_EXT_SKIP:
        return
    for m in GENERIC.finditer(line):
        if any(a <= m.start(2) < b for a, b in seen_spans):
            continue
        var, value = m.group(1), m.group(2)
        if PLACEHOLDER.search(value) or NOT_SECRET_VAR.search(var) or NOT_SECRET_VALUE.match(value):
            continue
        if re.match(r"\s*(\+|%|\.format\(|\.join\()", line[m.end():]):
            continue  # only a prefix of a value built at runtime, e.g. "audit-" + os.urandom(8).hex()
        if not re.search(r"\d", value) and not (re.search(r"[a-z]", value) and re.search(r"[A-Z]", value)):
            continue  # no digit and not mixed case: an identifier like "password_confirmation", not a secret
        yield (f"Possible hard-coded secret ({var})", "high", value)


def scan_public_prefix(line: str):
    for m in PUBLIC_PREFIX.finditer(line):
        yield m.group(1)


def is_text(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            return b"\0" not in f.read(4096)
    except OSError:
        return False


def walk(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            p = Path(dirpath) / fn
            try:
                if p.is_symlink() or p.stat().st_size > MAX_FILE:
                    continue
            except OSError:
                continue
            if is_text(p):
                yield p


def git(root: Path, *args) -> str:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, errors="replace")
    return r.stdout if r.returncode == 0 else ""


def scan_tree(root: Path):
    findings, public_vars = [], []
    for p in walk(root):
        rel = str(p.relative_to(root))
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            if len(line) > 5000:
                line = line[:5000]
            for name, sev, value in scan_line(line, rel):
                findings.append({"type": name, "severity": sev, "file": rel, "line": i, "secret": value})
            for var in scan_public_prefix(line):
                public_vars.append({"variable": var, "file": rel, "line": i})
    return findings, public_vars


def tracked_env_files(root: Path):
    files = git(root, "ls-files").splitlines()
    return [f for f in files if ENV_FILE.search(f) and not ENV_OK.search(f)]


def scan_history(root: Path):
    """Every added line in every commit on every ref. Returns findings keyed by secret."""
    out = subprocess.Popen(
        ["git", "-C", str(root), "log", "--all", "-p", "--no-color", "--no-ext-diff", "-U0",
         "--format=@@COMMIT %h %ad %an", "--date=short"],
        stdout=subprocess.PIPE, text=True, errors="replace")
    commit, path = None, None
    by_secret = {}
    for raw in out.stdout:
        line = raw.rstrip("\n")
        if line.startswith("@@COMMIT "):
            commit = line[9:]
            continue
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            continue
        if not line.startswith("+") or path is None:
            continue
        for name, sev, value in scan_line(line[1:5001], path):
            key = hashlib.sha256(value.encode()).hexdigest()
            entry = by_secret.setdefault(key, {"type": name, "severity": sev, "secret": value,
                                                "files": set(), "commits": []})
            entry["files"].add(path)
            entry["commits"].append(commit)  # newest first; last item = where it was introduced
    out.wait()
    env_added = []
    log = git(root, "log", "--all", "--diff-filter=A", "--name-only", "--format=@@COMMIT %h %ad", "--date=short")
    commit = None
    for line in log.splitlines():
        if line.startswith("@@COMMIT "):
            commit = line[9:]
        elif line and ENV_FILE.search(line) and not ENV_OK.search(line):
            env_added.append({"file": line, "commit": commit})
    return by_secret, env_added


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    if not args or "--help" in flags:
        print(__doc__)
        return 0
    root = Path(args[0]).resolve()
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    is_repo = bool(git(root, "rev-parse", "--git-dir"))

    findings, public_vars = scan_tree(root)
    env_tracked = tracked_env_files(root) if is_repo else []
    current = {hashlib.sha256(f["secret"].encode()).hexdigest() for f in findings}

    history, env_added, shallow = {}, [], False
    if "--history" in flags and is_repo:
        shallow = git(root, "rev-parse", "--is-shallow-repository").strip() == "true"
        history, env_added = scan_history(root)
        # "still in code" = the value is in one of its files on disk now (including skipped dirs)
        for k, v in history.items():
            if k in current:
                continue
            for f in v["files"]:
                try:
                    if v["secret"] in (root / f).read_text(encoding="utf-8", errors="replace"):
                        current.add(k)
                        break
                except OSError:
                    pass

    if "--json" in flags:
        def clean(f):
            f = dict(f)
            f["secret"] = mask(f["secret"])
            if "files" in f:
                f["files"] = sorted(f["files"])
            return f
        print(json.dumps({
            "files": [clean(f) for f in findings],
            "public_prefix_secrets": public_vars,
            "env_files_tracked": env_tracked,
            "history": [dict(clean(v), still_in_code=k in current, introduced_in=v["commits"][-1])
                        for k, v in history.items()],
            "env_files_ever_committed": env_added,
            "history_shallow": shallow,
        }, ensure_ascii=False, indent=2))
    else:
        print(f"# Secrets scan: {root}\n")
        print(f"## Current files — {len(findings)} finding(s)")
        for f in sorted(findings, key=lambda f: (SEV_ORDER.get(f["severity"], 9), f["file"], f["line"])):
            print(f"  [{f['severity']}] {f['type']}: {f['file']}:{f['line']}  {mask(f['secret'])}")
        print(f"\n## Secret-looking variables with a browser-exposed prefix — {len(public_vars)}")
        for v in public_vars:
            print(f"  [critical] {v['variable']}: {v['file']}:{v['line']}")
        if is_repo:
            print(f"\n## .env files tracked by Git — {len(env_tracked)}")
            for f in env_tracked:
                print(f"  [critical] {f}")
        else:
            print("\n(not a Git repository: .env tracking and history not checked)")
        if "--history" in flags and is_repo:
            if shallow:
                print("\n⚠️  Shallow clone: only part of the history was scanned. Run `git fetch --unshallow` first.")
            print(f"\n## Git history (all branches) — {len(history)} distinct secret(s)")
            for k, v in sorted(history.items(), key=lambda kv: SEV_ORDER.get(kv[1]["severity"], 9)):
                still = "STILL IN CODE" if k in current else "removed from code"
                print(f"  [{v['severity']}] {v['type']}: {mask(v['secret'])} — {', '.join(sorted(v['files']))}"
                      f" — introduced {v['commits'][-1]} — {still}")
            print(f"\n## .env files ever committed — {len(env_added)}")
            for e in env_added:
                print(f"  [critical] {e['file']} — added in {e['commit']}")
        print("\nEvery secret listed here must be treated as exposed: rotate it (check 25).")

    total = len(findings) + len(public_vars) + len(env_tracked) + len(history) + len(env_added)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
