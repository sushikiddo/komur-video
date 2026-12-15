"""HeyGen oturumu varsa özgün planlara hareket ekle."""
from __future__ import annotations

from pathlib import Path
import re
import shutil
import subprocess

from seylori import gorsel

_FALLBACK = "hareket: duran görsel + efekt"


def _cli() -> list[str] | None:
    home = Path.home()
    if node := shutil.which("node"):
        for source in (".claude", ".agents"):
            plugin = home / source / "skills/hyperframes/scripts/plugin-cli.mjs"
            if plugin.is_file():
                return [node, str(plugin)]
    # Windows'ta npm'nin .cmd başlatıcısı istemdeki metni kabuk komutu olarak yorumlayabilir.
    # Node ile npx'in JS girişini çalıştırmak, araç argümanlarını kabuktan uzak tutar.
    if npx := shutil.which("npx"):
        launcher = Path(npx)
        if launcher.suffix.lower() not in (".cmd", ".bat"):
            return [npx, "--no-install", "hyperframes"]
        script = launcher.parent / "node_modules/npm/bin/npx-cli.js"
        if node and script.is_file():
            return [node, str(script), "--no-install", "hyperframes"]
    return None


def _komut(cli: list[str], folder: Path, args: list[str], timeout: int) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(cli + args, cwd=folder, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, errors="replace", timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None


def run(work_dir: Path, enabled: bool = False, *, cancel=None) -> str:
    if not enabled or (cancel and cancel.is_set()) or not (cli := _cli()):
        return _FALLBACK
    work_dir = Path(work_dir).resolve()
    auth = _komut(cli, work_dir, ["auth", "status"], timeout=30)
    if auth is None or auth.returncode:
        return _FALLBACK
    status = f"{auth.stdout}\n{auth.stderr}".lower()
    if not re.search(r"\bsigned in\b", status) or re.search(r"\bnot signed in\b", status):
        return _FALLBACK

    originals = [plan for plan in gorsel.load(work_dir)["planlar"] if not plan.get("tekrar")]
    completed = 0
    for plan in originals:
        if cancel and cancel.is_set():
            break
        stem = f"gorsel/{plan['id']}"
        output = work_dir / f"{stem}.mp4"
        if output.is_file() and output.stat().st_size:
            completed += 1
            continue
        prompt = plan.get("hareket")
        if not isinstance(prompt, str) or not prompt.strip():
            continue
        # --aspect verilmez: CLI onu --first-frame ile birlikte reddediyor; oran ilk kareden gelir (9:16).
        res = _komut(
            cli, work_dir,
            ["media-use", "generate", "--type", "video", "--first-frame", f"{stem}.png",
             "--prompt", prompt, "--seconds", "5", "--out", f"{stem}.mp4"],
            timeout=600,
        )
        if res and not res.returncode and output.is_file() and output.stat().st_size:
            completed += 1
        else:
            output.unlink(missing_ok=True)
    if completed == len(originals) and completed:
        return "hareket: HeyGen"
    if completed:
        return f"{_FALLBACK} ({completed}/{len(originals)} özgün plan hareketli)"
    return _FALLBACK
