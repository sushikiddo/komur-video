"""Seylori için Pixabay müziği seç ve yeniden kullanım için önbellekle."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

CATALOG_FILE = Path(__file__).with_name("muzik-katalog.json")
CACHE_DIR = Path(__file__).resolve().parent.parent / "assets/seylori-muzik"


def sec(work_dir: Path, son_kullanilanlar: list[str]) -> dict:
    """Son 2 videoda çalmayan ilk parçayı seçer; katalog küçükse en uzun süredir çalmayanı.

    Katalogda yalnız davulsuz (en çok çok hafif davullu) 41 sn'lik aralığı olan parçalar ve o aralığın başı durur:
    Seylori'nin müziği davulsuz ya da boğuk davullu; belirgin beat videoyu kafe/motivasyon Reels'ine çeviriyor."""
    catalog = json.loads(CATALOG_FILE.read_text(encoding="utf-8"))
    recent = set(son_kullanilanlar[-2:])
    fresh = [item for item in catalog if item["id"] not in recent]
    if fresh:
        track = fresh[0]
    else:
        last = {track_id: i for i, track_id in enumerate(son_kullanilanlar)}
        track = min(catalog, key=lambda item: last.get(item["id"], -1))
    cached = CACHE_DIR / f"{track['id']}.mp3"
    if not cached.is_file() or not cached.stat().st_size:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=CACHE_DIR, suffix=".part", delete=False) as temporary:
            pending = Path(temporary.name)
        try:
            with urlopen(track["url"], timeout=30) as response, pending.open("wb") as output:
                shutil.copyfileobj(response, output)
            if not pending.stat().st_size:
                raise OSError("İndirilen dosya boş.")
            pending.replace(cached)
        except OSError as exc:
            raise RuntimeError(f"Müzik indirilemedi ({track['ad']}).") from exc
        finally:
            pending.unlink(missing_ok=True)

    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(cached, work_dir / "muzik.mp3")
    meta = {key: track[key] for key in ("id", "ad", "sanatci", "kaynak", "baslangic")}
    meta.update(dosya="muzik.mp3", lisans="Pixabay Content License")
    (work_dir / "muzik.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta
