"""Instagram uygulamasında eklenecek Seylori tarzı müzik önerileri.

Müzik videoya gömülmez; paylaşırken Instagram'ın kütüphanesinden seçilir (web'de müzik seçeneği yok).
Katalog, @seylorivideo'nun son 28 Reels'inde gerçekten çalan parçalardır (2026-12-16'da Instagram'daki
ses bağlantılarından okundu; `kullanim` o 28 videoda kaç kez çaldığı). Hepsi Instagram kütüphanesinde var.
Seçim videonun metnine göre yapılır: parçanın `konular` kökleri metinde geçtikçe puan artar.
Dinleme kesiti iTunes Search API'nin 30 sn'lik önizlemesinden alınır ve `.build/muzik-onizleme/` altında önbelleklenir.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / ".build" / "muzik-onizleme"

KATALOG = (
    {"id": "jakuzi-koca-bir-sacmalik", "ad": "Koca Bir Saçmalık", "sanatci": "Jakuzi", "kullanim": 9,
     "not": "Seylori'nin en çok kullandığı; hayatın anlamı, yorgunluk",
     "konular": ["hayat", "anlam", "saçma", "yorgun", "boşluk", "kendin", "insan", "neden"]},
    {"id": "balmorhea-remembrance", "ad": "Remembrance", "sanatci": "Balmorhea", "kullanim": 4,
     "not": "sözsüz piyano ve yaylı; anı, geçmiş",
     "konular": ["anı", "hatıra", "geçmiş", "çocuk", "anne", "baba", "eskiden", "hatırla", "zaman"]},
    {"id": "krobak-broken", "ad": "Broken (Are Little Victories by the Ship of Life)", "sanatci": "Krobak", "kullanim": 3,
     "not": "sözsüz post-rock; kırgınlık, hayal kırıklığı",
     "konular": ["kırıl", "kırgın", "acı", "ihanet", "güven", "yaral", "incin", "kaybet"]},
    {"id": "krobak-snowing", "ad": "It's Snowing Like It's the End of the World", "sanatci": "Krobak", "kullanim": 2,
     "not": "sözsüz post-rock; yalnızlık, veda",
     "konular": ["yalnız", "veda", "son", "kış", "sessiz", "gece", "uzak"]},
    {"id": "kamuran-akkor-bir-teselli-ver", "ad": "Bir Teselli Ver", "sanatci": "Kamuran Akkor", "kullanim": 2,
     "not": "Türk sanat müziği; keder, teselli",
     "konular": ["teselli", "keder", "dert", "ağla", "gözyaşı", "çare", "derman"]},
    {"id": "fairouz-konna-netlaka", "ad": "Konna Netlaka", "sanatci": "Fairouz", "kullanim": 2,
     "not": "nostaljik aşk; buluşma, özlem",
     "konular": ["özle", "sevgili", "aşk", "buluş", "beklemek", "bekle", "kavuş"]},
    {"id": "radiohead-let-down", "ad": "Let Down", "sanatci": "Radiohead", "kullanim": 1,
     "not": "beklenti ve hayal kırıklığı",
     "konular": ["beklenti", "hayal kırıklığı", "kalabalık", "sahte", "değersiz", "fark edil"]},
    {"id": "farazi-unutulanlar", "ad": "Unutulanlar", "sanatci": "Farazi", "kullanim": 1,
     "not": "Türkçe; unutulmak, geride kalmak",
     "konular": ["unut", "geride", "hatırlanma", "kaybol", "görünmez"]},
    {"id": "toygar-isikli-anlatamam", "ad": "Anlatamam", "sanatci": "Toygar Işıklı", "kullanim": 1,
     "not": "Türkçe film müziği; içine atmak, söyleyememek",
     "konular": ["anlat", "söyleyeme", "içine", "sus", "sessiz", "kimse bilmez", "sakla"]},
    {"id": "gripin-boyle-kahpedir-dunya", "ad": "Böyle Kahpedir Dünya", "sanatci": "Gripin", "kullanim": 1,
     "not": "Türkçe rock; haksızlık, kader",
     "konular": ["dünya", "haksız", "adalet", "kader", "emek", "nankör", "iyilik"]},
    {"id": "max-richter-daylight", "ad": "On the Nature of Daylight", "sanatci": "Max Richter", "kullanim": 1,
     "not": "sözsüz yaylı; yas, kayıp, ciddiyet",
     "konular": ["ölüm", "yas", "kayıp", "öl", "son nefes", "sonsuz", "mezar"]},
    {"id": "duman-kolay-degildir", "ad": "Kolay Değildir", "sanatci": "Duman", "kullanim": 1,
     "not": "Türkçe rock; ayrılık, vazgeçmek",
     "konular": ["ayrıl", "git", "vazgeç", "bırak", "zor", "terk", "bitti"]},
    {"id": "moayad-aljabal-floating", "ad": "Floating in Reverie", "sanatci": "Moayad Aljabal", "kullanim": 1,
     "not": "sözsüz, dingin; düşünce, kabulleniş",
     "konular": ["düşün", "huzur", "kabul", "sakin", "iç ses", "zihin", "felsefe"]},
)
BY_ID = {o["id"]: o for o in KATALOG}


def _puan(oneri: dict, metin: str) -> int:
    return sum(len(re.findall(re.escape(kok), metin)) for kok in oneri["konular"])


def sec(story: dict | None = None, son: list[list[str]] | None = None, n: int = 3) -> list[dict]:
    """Metne en uygun parçalar; eşitlikte Seylori'nin daha sık kullandığı önde.

    Son videolarda önerilen parçalar sona itilir ki her video aynı listeyi görmesin.
    """
    story = story or {}
    metin = " ".join(str(story.get(k, "")) for k in ("baslik", "metin", "aciklama")).lower()
    yakin = {ad for liste in (son or []) for ad in liste}
    sirali = sorted(KATALOG, key=lambda o: (o["id"] in yakin or o["ad"] in yakin, -_puan(o, metin), -o["kullanim"]))
    return [{k: o[k] for k in ("id", "ad", "sanatci", "not")} | {"onizleme": f"/api/seylori/music-preview/{o['id']}"}
            for o in sirali[:n]]


def onizleme(muzik_id: str, *, fetch=urlopen) -> Path | None:
    """Katalogdaki parçanın 30 sn'lik iTunes önizlemesi (yerel önbellek). Katalog dışı kimlik reddedilir."""
    oneri = BY_ID.get(muzik_id)
    if oneri is None:
        return None
    target = CACHE_DIR / f"{muzik_id}.m4a"
    if target.is_file() and target.stat().st_size:
        return target
    query = urlencode({"term": f"{oneri['sanatci']} {oneri['ad']}", "entity": "song", "limit": 5, "country": "TR"})
    with fetch("https://itunes.apple.com/search?" + query, timeout=15) as r:
        results = json.load(r).get("results", [])
    artist = oneri["sanatci"].lower()
    url = next((x.get("previewUrl") for x in results
                if x.get("previewUrl") and artist.split()[0] in x.get("artistName", "").lower()), None)
    if not url or not (urlparse(url).scheme == "https" and urlparse(url).hostname.endswith(".apple.com")):
        return None
    with fetch(url, timeout=30) as r:
        data = r.read(5_000_000)
    if not data:
        return None
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(target)
    return target
