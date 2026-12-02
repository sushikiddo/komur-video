from __future__ import annotations

import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Callable

from app import core

ROOT = Path(__file__).resolve().parent.parent
DRAFT = ROOT / "app" / "draft"


def _gemini_state_dir() -> Path:
    """Mac/Linux runner'ının (gemini-run.py) durum klasörü: kilit ve saklanan gizli dosyalar."""
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "gemini-delegate"


def _posix_runner() -> Path | None:
    candidates = []
    env_runner = os.environ.get("KOMUR_GEMINI_RUNNER")
    if env_runner:
        candidates.append(Path(env_runner).expanduser())
    home = Path.home()
    candidates += [
        home / ".claude" / "skills" / "gemini-delegate" / "gemini-run.py",
        home / "Projects" / "claude-skills" / "gemini-delegate" / "gemini-run.py",
    ]
    return next((c for c in candidates if c.is_file()), None)


def run_gemini(
    short_prompt: str,
    model: str,
    timeout: int,
    runner: Path | None = None,
    working_root: Path | None = None,
) -> tuple[int, str]:
    work_dir = working_root if working_root is not None else ROOT
    if runner is None:
        if os.name == "nt":
            user_profile = os.environ.get("USERPROFILE", "")
            runner = Path(user_profile) / ".claude" / "skills" / "gemini-delegate" / "gemini-run.ps1"
        else:
            runner = _posix_runner()
            if runner is None:
                return 127, (
                    "Gemini runner'ı (gemini-run.py) bulunamadı. KOMUR_GEMINI_RUNNER ile yolunu verin "
                    "ya da ~/Projects/claude-skills/gemini-delegate/gemini-run.py yerinde olsun."
                )

    if Path(runner).suffix.lower() == ".py":
        cmd = [
            sys.executable, str(runner),
            "--dir", str(work_dir),
            "--edit",
            "--hide-secrets",
            "--model", str(model),
            "--timeout-sec", str(timeout),
            "--prompt", str(short_prompt),
        ]
    else:
        cmd = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(runner),
            "-Dir",
            str(work_dir),
            "-Edit",
            "-HideSecrets",
            "-Model",
            str(model),
            "-Prompt",
            str(short_prompt),
        ]

    try:
        proc = subprocess.run(
            cmd,
            cwd=work_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout + 120,
        )
        combined_output = (proc.stdout or "") + (proc.stderr or "")
        return proc.returncode, combined_output
    except subprocess.TimeoutExpired:
        return 124, "zaman aşımı"
    except FileNotFoundError as e:
        return 127, f"Gemini runner'ı çalıştırılamadı: {e}"


def run_check(path: Path | str, banned: list[str] | None = None, require_world: bool = False,
              banned_styles: list[str] | None = None, require_visual_plan: bool = False) -> dict:
    cmd = [sys.executable, str(ROOT / "check_scenes.py"), str(path)]
    if banned:
        cmd += ["--banned", ",".join(banned)]
    if banned_styles:
        cmd += ["--banned-styles", ",".join(banned_styles)]
    if require_world:
        cmd.append("--require-world")
    if require_visual_plan:
        cmd.append('--require-visual-plan')
    proc = subprocess.run(
        cmd,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    res = core.parse_check(out, proc.returncode)
    res["text"] = out
    return res


def video_commits(limit: int = 15) -> list[tuple[str, str | None]]:
    """Son "Video NN:" commit'leri (yeniden eskiye): (konu, o committeki scenes.json ya da None)."""
    git = ["git", "--no-optional-locks", "-c", "core.quotepath=false"]
    try:
        log = subprocess.run(git + ["log", "--format=%H%x09%s", "-n", "200"], cwd=ROOT, capture_output=True,
                             text=True, encoding="utf-8", errors="replace")
    except Exception:
        return []
    out: list[tuple[str, str | None]] = []
    seen: set[str] = set()  # limit ayrı video numarası sayar; aynı videonun yeniden commit'leri sayılmaz
    for line in (log.stdout or "").splitlines():
        h, _, subject = line.partition("\t")
        m = re.match(r"\s*Video\s+(\d+)\s*:", subject)
        if not m:
            continue
        if m.group(1) not in seen and len(seen) >= limit:
            break
        seen.add(m.group(1))
        show = subprocess.run(git + ["show", f"{h}:scenes.json"], cwd=ROOT, capture_output=True,
                              text=True, encoding="utf-8", errors="replace")
        out.append((subject, show.stdout if show.returncode == 0 else None))
    return out


def run_render(log: Callable[[str], None]) -> int:
    cmd = [sys.executable, "-u", "build.py", "--render"]
    proc = subprocess.Popen(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.stdout is not None:
        for line in iter(proc.stdout.readline, ""):
            log(line.rstrip())
        proc.stdout.close()
    return proc.wait()


def run_preview(draft_path: Path | str, log: Callable[[str], None], options: dict | None = None, *, preview_dir: Path | None = None) -> int:
    """İlk 2 sahnenin ses önizlemesi (.build/preview.mp3); kökteki scenes.json'a dokunmaz, taslağı okur."""
    cmd = [sys.executable, "build.py", "--preview", str(draft_path)]
    if preview_dir is not None:
        cmd += ["--preview-dir", str(preview_dir)]
    for field, flag in (("mode", "--preview-mode"), ("start_scene", "--from-scene"), ("end_scene", "--to-scene")):
        if options and field in options:
            cmd += [flag, str(options[field])]
    if options and options.get("new_take"):
        cmd.append("--new-take")
    proc = subprocess.Popen(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.stdout is not None:
        for line in iter(proc.stdout.readline, ""):
            log(line.rstrip())
        proc.stdout.close()
    return proc.wait()


def git_snapshot() -> set[str]:
    res = subprocess.run(
        # core.quotepath=false: Türkçe karakterli yollar kaçış dizisi yerine düz yazılsın.
        # --no-optional-locks: durum sorgusu commit/checkout ile index.lock için çakışmasın.
        ["git", "--no-optional-locks", "-c", "core.quotepath=false", "status", "--porcelain", "--untracked-files=all"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return set(line for line in res.stdout.splitlines() if line)


def revert_outside_draft(before: set[str]) -> list[str]:
    current = git_snapshot()
    new_lines = current - before
    reverted: set[str] = set()

    draft_resolved = DRAFT.resolve()

    for line in new_lines:
        if len(line) < 3:
            continue
        status = line[:2]
        path_str = line[3:].strip()
        if " -> " in path_str:
            path_str = path_str.split(" -> ")[-1].strip()
        path_str = path_str.strip('"')

        norm_rel = path_str.replace("\\", "/")
        target_path = (ROOT / norm_rel).resolve()

        if norm_rel == "app/draft" or norm_rel.startswith("app/draft/"):
            continue
        try:
            if target_path.is_relative_to(draft_resolved):
                continue
        except AttributeError:
            # Fallback for Python < 3.9
            try:
                target_path.relative_to(draft_resolved)
                continue
            except ValueError:
                pass

        if status == "??":
            target = ROOT / norm_rel
            if target.is_file() or target.is_symlink():
                target.unlink(missing_ok=True)
            elif target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
        else:
            subprocess.run(
                ["git", "checkout", "--", norm_rel],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        reverted.add(norm_rel)

    return sorted(reverted)


def backup_dirty() -> dict[str, bytes]:
    """Taslak dışındaki, zaten değişmiş takipli dosyaların içeriği (Gemini'den önce alınır).

    git_snapshot farkı, önceden değişmiş bir dosyanın yeniden değişmesini göremez; bu yedek onu yakalar.
    """
    backup: dict[str, bytes] = {}
    for line in git_snapshot():
        if line.startswith("??") or len(line) < 4:
            continue
        rel = line[3:].strip().strip('"').split(" -> ")[-1].replace("\\", "/")
        path = ROOT / rel
        if rel.startswith("app/draft/") or not path.is_file():
            continue
        backup[rel] = path.read_bytes()
    return backup


def restore_dirty(backup: dict[str, bytes]) -> list[str]:
    """Yedekteki dosyalardan içeriği değişmiş olanları geri yazar; geri yazılanların listesi."""
    restored = []
    for rel, data in backup.items():
        path = ROOT / rel
        if not path.is_file() or path.read_bytes() != data:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            restored.append(rel)
    return sorted(restored)


def gemini_busy() -> bool:
    """Gemini runner'ı şu an çalışıyor mu? Runner run.lock'u paylaşımsız açık tutar
    ve çalışırken gizli dosyaları klasör dışına saklar."""
    if os.name != "nt":
        import fcntl

        lock = _gemini_state_dir() / "run.lock"
        if not lock.exists():
            return False
        try:
            with open(lock, "a") as fh:
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return True
                fcntl.flock(fh, fcntl.LOCK_UN)
                return False
        except OSError:
            return False

    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return False
    lock = Path(local_app_data) / "gemini-delegate" / "run.lock"
    if not lock.exists():
        return False
    try:
        with open(lock, "rb"):
            return False
    except PermissionError:
        return True
    except OSError:
        return False


def restore_secrets() -> bool:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return (ROOT / ".env").exists()

    hidden_dir = Path(local_app_data) / "gemini-delegate" / "hidden"
    if not hidden_dir.is_dir():
        return (ROOT / ".env").exists()

    def norm(p: str | Path) -> str:
        return os.path.normcase(os.path.abspath(str(p)).rstrip("\\/"))

    root_norm = norm(ROOT)

    for manifest_path in hidden_dir.glob("*/manifest.json"):
        try:
            content = manifest_path.read_text(encoding="utf-8-sig")
            data = json.loads(content)
        except Exception:
            continue

        target_dir = data.get("dir")
        if not target_dir or norm(target_dir) != root_norm:
            continue

        stash_dir = manifest_path.parent
        files_dir = stash_dir / "files"
        if not files_dir.is_dir():
            continue

        all_restored = True
        for src in list(files_dir.rglob("*")):
            if src.is_file():
                rel = src.relative_to(files_dir)
                dst = ROOT / rel
                if not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(src), str(dst))
                else:
                    all_restored = False

        if all_restored:
            shutil.rmtree(stash_dir, ignore_errors=True)

    return (ROOT / ".env").exists()


def commit_video(nn: int, title: str) -> str:
    targets = ["scenes.json", "index.html", "assets/voice.m4a"]
    cfg_path=ROOT/'scenes.json'
    if cfg_path.is_file():
        import supporting
        cfg=json.loads(cfg_path.read_text(encoding='utf-8'))
        for scene in cfg.get('scenes',[]):
            src=scene.get('support',{}).get('src')
            if src:
                supporting.media_path(src,ROOT)
                if src not in targets:targets.append(src)
    subprocess.run(
        ["git", "add", "--"] + targets,
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    subprocess.run(
        ["git", "commit", "-m", f"Video {nn:02d}: {title}", "--"] + targets,
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    res = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return res.stdout.strip()


def open_folder(path: Path | str) -> None:
    subprocess.Popen(["explorer", str(path)])
