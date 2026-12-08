"""Offline, redacted secret guard. Uses only Git and Python's standard library.

Exit codes: 0 clean, 1 suspected credential, 2 incomplete scan/error.
No content, credential values, Git stderr, or exception details are printed.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys


PATTERNS = (
    ("Google API key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("OpenAI-style key", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}")),
    ("Stripe live key", re.compile(r"\b[rs]k_live_[A-Za-z0-9]{16,}")),
    ("private key", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----")),
    ("credential in URL", re.compile(r"[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]{8,}@", re.I)),
    ("bearer token", re.compile(r"\bBearer\s+[A-Za-z0-9_.~-]{24,}", re.I)),
)
NAME = r"(?:api[_-]?key|password|passwd|client[_-]?secret|access[_-]?token|auth[_-]?token|token|secret|authorization)"
ASSIGNMENT = re.compile(
    r"(?<![\w])(?:[\w]+[_-])?" + NAME + r"[\"']?\s*[:=]\s*"
    r"(?:\"([^\"\r\n]*)\"|'([^'\r\n]*)'|([^\s,;#}\]]+))", re.I)
PLACEHOLDERS = {
    "test", "testdummy", "dummy", "fake", "example", "placeholder", "changeme",
    "your-api-key", "your-api-key-here", "your_api_key", "your_key_here",
    "your-token-here", "test-api-key", "test_api_key", "test-key", "test_key",
    "test-token", "test_token", "dummy-key", "dummy_key", "dummy-token",
    "dummy_token", "fake-key", "fake_key", "fake-token", "fake_token",
    "none", "null", "undefined", "password", "redacted", "[redacted]",
}


ALLOWLIST_FILE = ".secret-guard-allow"


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    kind: str
    revision: str = ""


def placeholder(value: str) -> bool:
    value = value.strip().lower()
    return (not value or value in PLACEHOLDERS or bool(re.fullmatch(r"[x*._<>-]+", value))
            or (value.startswith("<") and value.endswith(">")))


def private_env(path: str) -> bool:
    name = Path(path).name.lower()
    return (name == ".env" or name.startswith(".env.")) and name not in {
        ".env.example", ".env.sample", ".env.template"}


def load_allowlist(path: Path = Path(ALLOWLIST_FILE)) -> frozenset[tuple[str, str]]:
    if not path.is_file():
        return frozenset()
    entries: set[tuple[str, str]] = set()
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.rsplit(None, 1)
        if len(parts) == 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[1]):
            entries.add((parts[0], parts[1].lower()))
    return frozenset(entries)


def scan_bytes(
    path: str,
    data: bytes,
    revision: str = "",
    allowlist: frozenset[tuple[str, str]] = frozenset(),
) -> list[Finding]:
    found = []
    if private_env(path):
        found.append(Finding(path, 1, "environment file must remain untracked", revision))
    # Binary media is not decoded or printed. Text is scanned in full, without size caps.
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16", errors="replace")
    elif b"\0" in data:
        return found
    else:
        text = data.decode("utf-8-sig", errors="replace")
    for number, line in enumerate(text.splitlines(), 1):
        kinds = {kind for kind, pattern in PATTERNS if pattern.search(line)}
        for match in ASSIGNMENT.finditer(line):
            value = next((v for v in match.groups() if v is not None), "")
            # Unquoted environment/variable references are code, not literal credentials.
            literal = match.group(1) is not None or match.group(2) is not None
            if not literal and (re.search(r"[()${}]", value) or "." in value):
                continue
            if len(value) >= 8 and not placeholder(value):
                if literal or re.fullmatch(r"[A-Za-z0-9_+/-]{16,}={0,2}", value):
                    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
                    if (path, digest) in allowlist:
                        continue
                    kinds.add("credential assignment")
        found.extend(Finding(path, number, kind, revision) for kind in sorted(kinds))
    return found


def git(*args: str) -> bytes:
    result = subprocess.run(["git", *args], capture_output=True)
    if result.returncode:
        raise RuntimeError("Git operation failed")
    return result.stdout


def paths(data: bytes) -> list[str]:
    return [p.decode("utf-8", errors="surrogateescape") for p in data.split(b"\0") if p]


def scan_staged(allowlist: frozenset[tuple[str, str]] = frozenset()) -> tuple[list[Finding], int]:
    found = []
    changed = paths(git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"))
    for path in changed:
        found.extend(scan_bytes(path, git("show", ":" + path), allowlist=allowlist))
    return found, len(changed)


def scan_tree(allowlist: frozenset[tuple[str, str]] = frozenset()) -> tuple[list[Finding], int]:
    found = []
    names = sorted(set(paths(git("ls-files", "-c", "-o", "--exclude-standard", "-z"))))
    count = 0
    for name in names:
        path = Path(name)
        if not path.exists() and not path.is_symlink():
            continue  # A tracked deletion has no current working-tree content.
        if path.is_dir():
            raise RuntimeError("Submodule/directory requires a separate scan")
        # Never follow a symlink into an ignored secret file or outside this checkout.
        data = os.readlink(path).encode() if path.is_symlink() else path.read_bytes()
        found.extend(scan_bytes(name, data, allowlist=allowlist))
        count += 1
    return found, count


def scan_history(allowlist: frozenset[tuple[str, str]] = frozenset()) -> tuple[list[Finding], int]:
    found = []
    count = 0
    # Blob IDs are shared across filenames. Check names independently so an empty
    # .env copied from another file cannot disappear behind blob deduplication.
    env_names = set()
    for commit in git("rev-list", "--all").splitlines():
        revision = commit.decode()
        for path in paths(git("ls-tree", "-r", "--name-only", "-z", revision)):
            if private_env(path) and path not in env_names:
                env_names.add(path)
                found.append(Finding(path, 1, "environment file must remain untracked", revision[:12]))
    # Scan every unique reachable blob, including deleted files and all local refs.
    records = git("rev-list", "--objects", "--all").splitlines()
    process = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert process.stdin is not None and process.stdout is not None
    try:
        for record in records:
            oid, _, raw_path = record.partition(b" ")
            process.stdin.write(oid + b"\n")
            process.stdin.flush()
            header = process.stdout.readline().split()
            if len(header) != 3:
                raise RuntimeError("Missing Git object")
            size = int(header[2])
            data = process.stdout.read(size)
            if len(data) != size or process.stdout.read(1) != b"\n":
                raise RuntimeError("Incomplete Git object")
            if header[1] != b"blob":
                continue
            path = raw_path.decode("utf-8", errors="replace") or "(unnamed blob)"
            findings = scan_bytes(path, data, allowlist=allowlist)
            count += 1
            if findings:
                revisions = git("log", "--all", "--format=%H", "--find-object=" + oid.decode()).decode().splitlines()
                revision = revisions[-1] if revisions else oid.decode()
                found.extend(Finding(f.path, f.line, f.kind, revision[:12]) for f in findings
                             if f.kind != "environment file must remain untracked")
    finally:
        process.stdin.close()
        process.stdout.close()
        if process.wait() != 0:
            raise RuntimeError("Git object scan failed")
    return found, count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--staged", action="store_true", help="scan changed index blobs before commit")
    mode.add_argument("--tree", action="store_true", help="scan tracked and nonignored working files")
    mode.add_argument("--history", action="store_true", help="scan all reachable Git history blobs")
    args = parser.parse_args()
    try:
        root = git("rev-parse", "--show-toplevel").decode().strip()
        os.chdir(root)
        if args.history and git("rev-parse", "--is-shallow-repository").strip() == b"true":
            raise RuntimeError("Full history required")
        allowlist = load_allowlist()
        found, count = (
            scan_staged(allowlist) if args.staged
            else scan_history(allowlist) if args.history
            else scan_tree(allowlist)
        )
        for finding in sorted(set(found), key=lambda f: (f.path, f.line, f.kind, f.revision)):
            revision = " [commit " + finding.revision + "]" if finding.revision else ""
            # Escape control characters to prevent forged multiline diagnostics.
            path = finding.path.encode("unicode_escape").decode("ascii")
            print(f"{path}:{finding.line}: {finding.kind}{revision}; value redacted")
        print(f"Secret guard: {count} files/blobs scanned; {len(set(found))} findings.")
        return 1 if found else 0
    except (OSError, RuntimeError, ValueError):
        print("Secret guard: incomplete scan; check Git access, full history, and file permissions.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
