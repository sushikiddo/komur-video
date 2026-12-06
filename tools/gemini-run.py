#!/usr/bin/env python3
"""Run one task on Gemini through the Antigravity CLI (agy) in headless mode.

Mac/Linux runner with the same behaviour as gemini-run.ps1 (stdlib only):
  python3 gemini-run.py --prompt "..." [--dir PATH] [--edit] [--hide-secrets]
                        [--model ID] [--timeout-sec 600] [--wait-sec 900]
Without --edit Gemini runs in plan mode (read-only). With --edit it may edit files.
--hide-secrets moves secret files (.env*, *.key, *.pem, ...) out of the folder for the
run and puts them back afterwards, so Gemini cannot see them at all.
One run at a time: a second run waits up to --wait-sec for the first, then exits 4.
Exit codes: 127 agy missing, 2 bad dir, 3 denied twice, 4 lock busy, else agy's code.
"""
import argparse
import fcntl
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path

SECRET_NAMES = [".env", ".env.*", "*.key", "*.pem", "*.p12", "*.pfx",
                "credentials*.json", "secrets*.json", "id_rsa*"]
SKIP_DIRS = {".git", "node_modules"}
PROMPT_FILE_LIMIT = 6000  # long briefs go through a file, like the Windows runner


def state_dir():
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / "gemini-delegate"


def warn(msg):
    print(f"WARNING: {msg}", file=sys.stderr)


def run_log(state, msg):
    with open(state / "runs.log", "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} pid={os.getpid()} {msg}\n")


def try_lock(state):
    """Hold the runner lock until the caller closes the returned file."""
    fh = (state / "run.lock").open("a")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)  # released by the OS if killed
    except BaseException:
        fh.close()
        raise
    return fh


def acquire_lock(state, wait_sec):
    deadline = time.monotonic() + wait_sec
    noted = False
    while True:
        try:
            return try_lock(state)
        except BlockingIOError:
            if time.monotonic() >= deadline:
                print(f"Another Gemini run is still going (waited {wait_sec} s). Try again later.",
                      file=sys.stderr)
                sys.exit(4)
            if not noted:
                warn("Another Gemini run is going; waiting for it to finish.")
                noted = True
            time.sleep(3)


def restore_stash(stash, work_dir, *, log=False):
    try:
        man = json.loads((stash / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(man, dict) or man.get("dir") != work_dir:
        return None
    rels = man.get("files")
    if not isinstance(rels, list) or not all(isinstance(rel, str) and rel for rel in rels):
        return None

    root, files = Path(work_dir), stash / "files"
    if stash.is_symlink() or files.is_symlink():
        return None
    failed, moved = [], 0
    for rel in map(Path, rels):
        if rel.is_absolute() or not rel.parts or ".." in rel.parts or "\0" in str(rel):
            failed.append("invalid manifest path")
            continue
        src, dst = files / rel, root / rel
        try:
            try:
                src.lstat()
            except FileNotFoundError:
                continue  # Already restored or never moved before the interruption.
            if (not src.parent.resolve().is_relative_to(files.resolve())
                    or not dst.parent.resolve().is_relative_to(root)):
                failed.append(f"{rel} (path leaves its folder)")
                continue
            if os.path.lexists(dst):
                failed.append(f"{rel} (a file with that name exists again)")
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
        except (OSError, RuntimeError):
            failed.append(f"{rel} (could not move the hidden copy)")
            continue
        moved += 1
    if not failed:
        shutil.rmtree(stash, ignore_errors=True)
    elif log:
        warn(f"Hidden copies kept in {stash}: " + "; ".join(failed))
        run_log(stash.parent.parent, f"restore-failed {stash} {'; '.join(failed)}")
    return moved


def restore_leftovers(state, work_dir, *, log=False):
    """Restore stashes for work_dir while the caller holds the runner lock."""
    for manifest in (state / "hidden").glob("*/manifest.json"):
        old = manifest.parent
        n = restore_stash(old, work_dir, log=log)
        if log and n is not None:
            if n:
                warn(f"Put back {n} secret file(s) that an earlier interrupted run had left hidden ({old.name}).")
            run_log(state, f"leftover-stash {old.name} restored={n}")


def hide_secrets(state, work_dir):
    rels = []
    for root, dirs, files in os.walk(work_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if any(fnmatch.fnmatchcase(name, p) for p in SECRET_NAMES):
                rels.append(os.path.relpath(os.path.join(root, name), work_dir))
    if not rels:
        return None
    stash = state / "hidden" / uuid.uuid4().hex
    (stash / "files").mkdir(parents=True)
    # Manifest first, so an interrupted run can always be undone.
    (stash / "manifest.json").write_text(json.dumps({"dir": work_dir, "files": rels}), encoding="utf-8")
    for rel in rels:
        dst = stash / "files" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(os.path.join(work_dir, rel), str(dst))
    warn(f"Hid {len(rels)} secret file(s) for this run: {', '.join(rels)}")
    run_log(state, f"hid {len(rels)} stash={stash.name} files={','.join(rels)}")
    return stash


# agy 1.5.x (Mac, Nov 2026) has no list_dir/grep_search/find_by_name: its only read tool is
# read_file, which needs absolute paths and cannot list folders. So the runner lists the files
# itself and puts that list in the prompt.
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".icns", ".mp3", ".wav", ".ogg",
              ".m4a", ".mp4", ".mov", ".webm", ".ttf", ".otf", ".woff", ".woff2", ".zip", ".gz",
              ".exe", ".dll", ".so", ".dylib", ".pyc", ".db", ".sqlite", ".pdf"}
LIST_SKIP_DIRS = SKIP_DIRS | {".venv", "venv", "__pycache__", ".pytest_cache", "dist", "build",
                              ".build", "out", ".next", ".cache"}
MAX_LISTED = 1500


def file_listing(work_dir):
    shown, skipped = [], []
    for root, dirs, files in os.walk(work_dir):
        rel_root = os.path.relpath(root, work_dir)
        for d in sorted(dirs):
            if d in LIST_SKIP_DIRS:
                skipped.append(os.path.normpath(os.path.join(rel_root, d)) + "/")
        dirs[:] = sorted(d for d in dirs if d not in LIST_SKIP_DIRS)
        for name in sorted(files):
            rel = os.path.normpath(os.path.join(rel_root, name))
            if any(fnmatch.fnmatchcase(name, p) for p in SECRET_NAMES) or name.startswith(".gemini-task-"):
                continue
            if os.path.splitext(name)[1].lower() in BINARY_EXT:
                skipped.append(rel)
            else:
                shown.append(rel)
    more = ""
    if len(shown) > MAX_LISTED:
        more = f"\n(... and {len(shown) - MAX_LISTED} more text files not listed)"
        shown = shown[:MAX_LISTED]
    text = "\n".join(shown) + more
    if skipped:
        text += "\n\nNot listed (binary files or build/dependency folders; name them only if relevant):\n" + \
                "\n".join(skipped[:200])
    return text


def footer(edit, work_dir):
    tools = "read_file, edit_file and write_file" if edit else "read_file"
    change = "- Change only the files the task names.\n" if edit else ""
    changed = " and changed" if edit else ""
    return f"""

---
Rules (you are a helper; another agent checks your answer):
- Do the task yourself in this conversation, using only {tools}. Never call run_command, run_workflow, swarm, subagents, schedule, search_web or skills: nobody can approve them here and the run ends with no answer.
- read_file needs ABSOLUTE paths: the working folder is {work_dir}, so read e.g. {work_dir}/README.md. read_file cannot open folders; use the file list below instead of listing folders.
- Be quick: every step is a slow round trip. Put independent read_file calls in the same step. Stop as soon as you can answer.
- Searches ("where is X defined/used", "which files mention Y"): pick likely files from the list by name first, read those, widen only if needed.
- Summaries, overviews and reviews: read every source, config and doc file in scope; for a very large file read its key parts. Never guess what an unread file does.
- Stay inside the working folder. Do not open binary files or secrets (.env, *.key, credentials); name them only.
{change}- Answer first, then a short report (at most 30 lines): the files you read{changed}; for summaries and reviews also the files you saw but did not read and why. Never write "nothing skipped" unless true.
- Cite path:line instead of pasting files. Plain paths relative to the working folder; no file:/// or markdown links.

Files in the working folder (relative paths):
{file_listing(work_dir)}
"""


RETRY_NOTE = """IMPORTANT: your previous attempt at this task was cancelled because you called {0}, which cannot run here.
This time use only read_file{1} with absolute paths. No run_command, run_workflow, swarm or subagents.

"""


def fix_links(text, work_dir):
    # Gemini sometimes ignores the plain-path rule; rewrite file:/// links to relative paths.
    text = re.sub(r"\[([^\]]*)\]\(file:///[^)]*\)", r"\1", text)
    text = text.replace("file://" + work_dir.rstrip("/") + "/", "")
    text = text.replace("file:///", "/")
    return text.replace(work_dir.rstrip("/") + "/", "")  # absolute paths -> relative


def find_denial(log_text, out_text):
    # Same signals as the Windows runner: an explicit soft-deny, an approved=false
    # confirmation (seen for shell commands), or agy saying it produced no output.
    m = re.search(r'soft-denying tool confirmation "([^"]+)"', log_text)
    if m:
        return m.group(1)
    if (re.search(r"Tool confirmation for conversation \S+ step \d+ \([^)]*approved=false\)", log_text)
            or "no output produced" in out_text):
        return "a tool that needs approval (likely a shell command)"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--dir", default=os.getcwd())
    ap.add_argument("--edit", action="store_true")
    ap.add_argument("--hide-secrets", action="store_true")
    ap.add_argument("--model", default="gemini-3.8-flash-medium")
    ap.add_argument("--timeout-sec", type=int, default=600)
    ap.add_argument("--wait-sec", type=int, default=900)
    a = ap.parse_args()

    agy = shutil.which("agy")
    if not agy:
        print("agy (Antigravity CLI) not found on PATH.", file=sys.stderr)
        return 127
    if not os.path.isdir(a.dir):
        print(f"Directory not found: {a.dir}", file=sys.stderr)
        return 2
    work_dir = os.path.realpath(a.dir)

    state = state_dir()
    state.mkdir(parents=True, exist_ok=True)
    lock = acquire_lock(state, a.wait_sec)
    run_log(state, f"start dir={work_dir} hide={a.hide_secrets} edit={a.edit}")
    restore_leftovers(state, work_dir, log=True)

    stash = task_file = None
    code = 1
    try:
        if a.hide_secrets:
            stash = hide_secrets(state, work_dir)

        body = a.prompt
        if len(a.prompt) > PROMPT_FILE_LIMIT:
            task_file = Path(work_dir) / f".gemini-task-{uuid.uuid4().hex[:8]}.md"
            task_file.write_text(a.prompt, encoding="utf-8")
            body = (f"Your task is written in the file {task_file.name} in the working folder. "
                    "Read that file first with view_file and do exactly what it says. "
                    "Do not edit or mention that file.")

        mode = "accept-edits" if a.edit else "plan"
        denied = None
        out = ""
        for attempt in (1, 2):
            text = body + footer(a.edit, work_dir)
            if denied:
                text = RETRY_NOTE.format(denied, ", edit_file and write_file" if a.edit else "") + text
            fd, log_path = tempfile.mkstemp(prefix="agy-", suffix=".log", dir=state)
            os.close(fd)
            try:
                proc = subprocess.run(
                    [agy, "-p", text, "--mode", mode, "--model", a.model,
                     "--print-timeout", f"{a.timeout_sec}s", "--log-file", log_path],
                    cwd=work_dir, capture_output=True, text=True, encoding="utf-8",
                    errors="replace", timeout=a.timeout_sec + 120)
                code = proc.returncode
                out = "\n".join(l for l in (proc.stdout + proc.stderr).splitlines())
            except subprocess.TimeoutExpired:
                code, out = 124, "zaman aşımı (timeout)"
            log_text = Path(log_path).read_text(encoding="utf-8", errors="replace")
            os.remove(log_path)
            denied = find_denial(log_text, out)
            if not denied:
                break
            if attempt == 1:
                warn(f"Gemini called {denied}, which headless mode denies; retrying once.")

        print(fix_links(out, work_dir))
        if denied:
            print(f"Gemini run ended without a real answer: it called {denied}, "
                  "which needs approval and was denied in headless mode.", file=sys.stderr)
            code = 3
        return code
    finally:
        if task_file:
            task_file.unlink(missing_ok=True)
        if stash:
            n = restore_stash(stash, work_dir, log=True)
            run_log(state, f"restored {n} stash={stash.name}")
        run_log(state, f"end exit={code}")
        lock.close()


if __name__ == "__main__":
    sys.exit(main())
