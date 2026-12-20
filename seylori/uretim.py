"""Seylori akışının dosya üretimi ve teslim adımları."""
from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from app import core
import output_layout
from seylori import gorsel, hareket as hareket_adimi, ses as ses_adimi, yazar

ROOT = Path(__file__).resolve().parent.parent
_OUTPUTS = {
    "video": ("video.mp4", ".mp4"),
    "kapak": ("kapak.png", "-kapak.png"),
    "aciklama": ("aciklama.txt", "-aciklama.txt"),
}


def yaz(fikir: str, work_dir: Path, son_konular: list) -> dict:
    return yazar.yaz(fikir, work_dir, son_konular)


def gorseller(work_dir: Path, hareket: bool = False, *, cancel=None) -> str:
    work_dir = Path(work_dir)
    gorsel.run(work_dir, ["hepsi"])
    shots = work_dir / "gorsel"
    eksikler = [plan["id"] for plan in gorsel.load(work_dir)["planlar"]
                if not (shots / f"{plan['id']}.png").is_file()]
    if eksikler:
        raise RuntimeError("Plan görselleri eksik (" + ", ".join(eksikler) + "). Yeniden dene.")
    return hareket_adimi.run(work_dir, enabled=hareket, cancel=cancel)


def ses(work_dir: Path, *, voice: str = "Eric") -> dict:
    return ses_adimi.run(Path(work_dir), voice=voice)


def render(work_dir: Path) -> dict:
    work_dir = Path(work_dir).resolve()
    try:
        from seylori.render import render as render_video
    except ImportError as exc:
        if not (exc.name or "").startswith("PIL"):
            raise
        uvx = shutil.which("uvx")
        if not uvx:
            raise RuntimeError("Pillow gerekli: pip install pillow") from exc
        try:
            proc = subprocess.run(
                [uvx, "--no-env-file", "--with", "pillow", "python", "-m", "seylori.render", str(work_dir)],
                cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
        except FileNotFoundError as missing:
            raise RuntimeError("Pillow gerekli: pip install pillow") from missing
        if proc.returncode:
            if not proc.stdout and ("Failed to spawn" in proc.stderr or "No module named 'PIL'" in proc.stderr):
                raise RuntimeError("Pillow gerekli: pip install pillow")
            raise RuntimeError("Seylori videosu oluşturulamadı. Pillow ve FFmpeg kurulumunu kontrol et.")
        try:
            # Mevcut komut satırı arayüzü sonuç sözlüğünü Python biçiminde yazıyor.
            result = ast.literal_eval(proc.stdout.strip().splitlines()[-1])
        except (ValueError, SyntaxError, IndexError):
            raise RuntimeError("Seylori render sonucu okunamadı.") from None
    else:
        result = render_video(work_dir)
    if not isinstance(result, dict) or result.get("rc") != 0:
        raise RuntimeError("Seylori videosu oluşturulamadı.")
    return result


def _next_number(out_dir: Path) -> int:
    try:
        proc = subprocess.run(["git", "log", "--format=%s", "-n", "200"], cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        git_log = proc.stdout if proc.returncode == 0 else ""
    except OSError:
        git_log = ""
    try:
        current_slug = json.loads((ROOT / "scenes.json").read_text(encoding="utf-8-sig")).get("slug", "")
    except (OSError, ValueError, AttributeError):
        current_slug = ""
    nn = core.next_number(out_dir, git_log, str(current_slug or ""))
    # Mevcut tarama iki basamaklı çıktıları kapsıyor. 100 ve sonrası da artmalı.
    longer = [int(match[1]) for path in out_dir.glob("*.mp4")
              if (match := re.match(r"^(\d{3,})-", path.name))]
    return max(nn, max(longer, default=0) + 1)


def teslim(work_dir: Path, out_dir: Path) -> dict:
    work_dir = Path(work_dir).resolve()
    out_dir = Path(out_dir).resolve()
    slug = gorsel.load(work_dir).get("slug")
    if not isinstance(slug, str) or not yazar.SLUG.fullmatch(slug):
        raise ValueError("Seylori çıktı adı geçersiz.")
    topic = re.sub(r"^\d+-", "", slug)
    for filename, _ in _OUTPUTS.values():
        source = work_dir / filename
        if source.is_symlink() or not source.is_file() or not source.stat().st_size:
            raise RuntimeError(f"Seylori teslim dosyası eksik ({filename}).")

    out_dir.mkdir(parents=True, exist_ok=True)
    output_layout.sources(out_dir).mkdir(parents=True, exist_ok=True)
    nn = _next_number(out_dir)
    while True:
        output_slug = f"{nn:02d}-{topic}"
        targets = {role: output_layout.destination(out_dir, output_slug + suffix) for role, (_, suffix) in _OUTPUTS.items()}
        if not any(path.exists() or path.is_symlink() for path in targets.values()):
            break
        nn += 1

    with TemporaryDirectory(prefix=".seylori-", dir=out_dir) as folder:
        pending = Path(folder)
        for filename, _ in _OUTPUTS.values():
            shutil.copy2(work_dir / filename, pending / filename)
        installed = []
        try:
            # Videoyu en son yayımla, dosya göründüğünde kapak ve açıklama da hazır olsun.
            for role in ("kapak", "aciklama", "video"):
                path = targets[role]
                if path.exists() or path.is_symlink():
                    raise FileExistsError("Seylori teslim adı kullanımda. Yeniden dene.")
                (pending / _OUTPUTS[role][0]).replace(path)
                installed.append(path)
        except BaseException:
            for path in installed:
                path.unlink(missing_ok=True)
            raise
    return {"slug": output_slug, **{role: str(path) for role, path in targets.items()}}
