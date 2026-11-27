"""Konuya göre arka plan ikonları: HeyGen ikon kataloğundan indirme/önbellek, ikon seçimi ve sahne HTML/JS parçaları.

scenes.json sahnesi: "bg": "<İngilizce, 1-3 kelimelik somut nesne>"; kökte "bg": false hepsini kapatır.
Hiçbir hata render'ı düşürmez: UYARI basılır, o sahne görselsiz çıkar. Tasarım:
docs/superpowers/specs/2026-11-27-arka-plan-gorselleri-design.md
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent

BG_DIR = "assets/bg"
FETCH_TIMEOUT = 60
COUNT = 4
MAIN_FILL_MAX = 0.35  # ana ikon için en çok bu kadar dolu olmalı
BASE_OPACITY = 0.17
MIN_OPACITY = 0.08
FILL_REF = 0.25

ART_CSS = """.bgart { position: absolute; inset: 0; overflow: hidden; pointer-events: none; }
      .bgart i { position: absolute; display: block; background: var(--accent);
        -webkit-mask: var(--img) center / contain no-repeat; mask: var(--img) center / contain no-repeat; }
      .bg-main { width: 880px; height: 880px; left: 100px; top: 360px; }
      .bg-sat { width: 250px; height: 250px; background: var(--muted); opacity: 0.15; }
      .bg-sat.s1 { left: -30px; top: 150px; } .bg-sat.s2 { right: -20px; top: 1330px; }"""


def query_slug(q: str) -> str:
    """Önbellek dosya adı öneki: küçük harf ascii, harf/rakam dışı her şey '-'."""
    return re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")


def fill_ratio(png_path, run=subprocess.run) -> float:
    """Alfa > 0 olan piksellerin oranı (ffmpeg ile, ek paket yok)."""
    cmd = [shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-i", str(png_path),
           "-vf", "format=rgba,alphaextract,format=gray", "-f", "rawvideo", "-"]
    res = run(cmd, capture_output=True, timeout=30)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError("doluluk ölçülemedi")
    data = res.stdout
    return sum(1 for b in data if b > 0) / len(data)


def pick(fills: list[float]) -> dict:
    """Ana ikon: doluluğu <= 0.35 olan ilk aday, yoksa en az dolu; uydular kalan ilk ikisi."""
    main = next((i for i, f in enumerate(fills) if f <= MAIN_FILL_MAX), None)
    if main is None:
        main = min(range(len(fills)), key=lambda i: fills[i])
    f = fills[main]
    scale = 1.0 if f <= 0 else min(1.0, FILL_REF / f)
    opacity = max(MIN_OPACITY, round(BASE_OPACITY * scale, 3))
    sats = [i for i in range(len(fills)) if i != main][:2]
    return {"main": main, "sats": sats, "opacity": opacity}


def _cached(root: Path, slug: str) -> list[Path]:
    return sorted((root / BG_DIR).glob(f"{slug}-*.png"))


def _fetch(query: str, slug: str, run, root: Path) -> list[Path]:
    cmd = [shutil.which("node") or "node", str(root / "tools" / "bg_fetch.mjs"), "--query", query,
           "--out-dir", str(root / BG_DIR), "--count", str(COUNT), "--prefix", slug]
    res = run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=FETCH_TIMEOUT)
    if res.returncode != 0:
        raise RuntimeError((res.stderr or res.stdout or "bilinmeyen hata").strip()[-200:])
    files = json.loads((res.stdout or "").strip().splitlines()[-1])["files"]
    paths = [Path(p) for p in files if Path(p).exists()]
    if not paths:
        raise RuntimeError("ikon bulunamadı")
    return sorted(paths)


def ensure_icons(cfg: dict, run=subprocess.run, root: Path = ROOT) -> None:
    """bg alanı olan her sahneye cfg'de '_bgart' ekler; hata olursa UYARI ile o sahneyi atlar."""
    if cfg.get("bg") is False:
        return
    for s in cfg.get("scenes", []):
        q = s.get("bg")
        if not isinstance(q, str) or not q.strip():
            continue
        try:
            slug = query_slug(q)
            if not slug:
                raise RuntimeError("sorgu boş")
            files = _cached(root, slug) or _fetch(q.strip(), slug, run, root)
            res = pick([fill_ratio(p) for p in files])
            rel = lambda i: f"{BG_DIR}/{files[i].name}"  # noqa: E731
            s["_bgart"] = {"main": rel(res["main"]), "sats": [rel(i) for i in res["sats"]],
                           "opacity": res["opacity"]}
        except Exception as e:  # noqa: BLE001 - görsel asla render'ı düşürmez
            print(f"UYARI: {s.get('id', '?')} arka plan görseli alınamadı: {e}")


def art_html(s: dict) -> str:
    a = s["_bgart"]
    sats = "".join(f'<i class="bg-sat s{k}" style="--img:url({p})"></i>' for k, p in enumerate(a["sats"], 1))
    return (f'<div class="bgart" data-layout-allow-overlap>'
            f'<i class="bg-main" style="--img:url({a["main"]});opacity:{a["opacity"]}"></i>{sats}</div>')


def art_js(s: dict) -> list[str]:
    t, d, sid = s["start"], s["dur"], f"#sc-{s['id']}"
    js = [f'tl.fromTo("{sid} .bg-main", {{scale: 0.82, rotation: -5}}, {{scale: 1.1, rotation: 5, duration: {d}, '
          f'ease: "none", immediateRender: false}}, {t});',
          f'tl.from("{sid} .bgart i", {{opacity: 0, duration: 0.7, ease: "power1.out"}}, {t});']
    if s["_bgart"]["sats"]:
        js.append(f'tl.fromTo("{sid} .bg-sat", {{y: 50}}, {{y: -50, duration: {d}, ease: "none", '
                  f'immediateRender: false}}, {t});')
    return js
