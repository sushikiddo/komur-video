"""Bir dünyayı deneme videosuyla önizler (ses üretmez, ElevenLabs kullanmaz).

Kullanım: python tools/world_preview.py <dünya> [deneme]   (deneme: tests/fixtures/<ad>.json, varsayılan demo_timed;
anlatım motoru için anlatim_demo)
Kökteki index.html'i o deneme dosyasından o dünyayla yazar ve
her sahnenin orta anını yazdırır (snapshot --at için). İş bitince:
git checkout index.html
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build  # noqa: E402


def main(world: str, fixture: str = "demo_timed") -> None:
    cfg = json.loads((ROOT / "tests" / "fixtures" / f"{fixture}.json").read_text(encoding="utf-8"))
    cfg["world"] = world
    build.TMP.mkdir(exist_ok=True)
    build.build_html(cfg, cfg["total"])
    mids = [round(s["start"] + s["dur"] / 2, 2) for s in cfg["scenes"]]
    print(",".join(str(m) for m in mids))


if __name__ == "__main__":
    main(*sys.argv[1:3])
