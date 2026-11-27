"""Bir dünyayı önizler, HyperFrames kontrolünü çalıştırır ve yalnızca önemli bulguları yazar.

Kullanım: python tools/world_check.py <dünya>
Deneme verisinden gelen bilinen uyarılar (iç içe yapı, dosya uzunluğu, okuma süresi) gösterilmez.
Sonra: git checkout index.html
"""

from __future__ import annotations

import glob
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
NOISE = {"nested_structure_needs_subcomposition", "composition_file_too_large", "line_unread"}


def findings(o):
    if isinstance(o, dict):
        if o.get("severity") in ("error", "warning") and o.get("code"):
            yield o
        for v in o.values():
            yield from findings(v)
    elif isinstance(o, list):
        for v in o:
            yield from findings(v)


def main(world: str, fixture: str = "demo_timed") -> int:
    subprocess.run([sys.executable, str(ROOT / "tools" / "world_preview.py"), world, fixture], check=True,
                   capture_output=True)
    npx = shutil.which("npx") or "npx"
    subprocess.run([npx, "--yes", "hyperframes@0.9.104", "check"], cwd=ROOT, capture_output=True)
    report = max(glob.glob(str(ROOT / ".hyperframes/artifacts/checks/*.json")), key=os.path.getmtime)
    seen, bad = set(), 0
    for f in findings(json.load(open(report, encoding="utf-8"))):
        if f["code"] in NOISE:
            continue
        key = (f["code"], f.get("selector"), f.get("message"))
        if key in seen:
            continue
        seen.add(key)
        bad += f["severity"] == "error"
        print(f'{f["severity"]} {f["code"]} t={f.get("time")} {f.get("selector", "")} '
              f'"{str(f.get("text", ""))[:40]}" {str(f.get("message"))[:140]}')
    print(f"{world}: {bad} hata")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
