"""Anlatım çeşitliliği: sahne düzenleri, Kömür konumları, efektler (build.py ve check_scenes.py ortak).

Hepsi isteğe bağlıdır: scenes.json'da `layout`, `komur`, `fx` yoksa video bugünkü gibi görünür.
"""

from __future__ import annotations

import zlib

LAYOUTS = ("kart", "yan", "dev", "yakin", "ust", "sinema")
KOMUR = ("orta", "sol", "sag", "kose", "buyuk", "gizli")
FX = ("itis", "kayma", "parcacik", "sarsinti", "vurgu")
MAX_FX = 2

# Yazar istemi için tek satırlık açıklamalar (app/core.py {layouts}/{komur}/{fx} yer tutucuları)
LAYOUT_DESC = {
    "kart": "başlık üstte, kart ortada (varsayılan)",
    "yan": "kart Kömür'ün karşısına kayar, konuşma balonu kuyruğu Kömür'e bakar",
    "dev": "kart yok, başlık satırları ekranı dolduran dev yazı (visual none olmalı)",
    "yakin": "kart yok, Kömür büyük ve ortada, başlık üstte (visual none olmalı)",
    "ust": "kart üstte, başlık kartın altında",
    "sinema": "tam ekran görsel, yavaş hareket ve sert kadraj kesmeleri",
}
KOMUR_DESC = {
    "orta": "altta ortada", "sol": "sol altta küçük", "sag": "sağ altta küçük",
    "kose": "köşede çok küçük", "buyuk": "büyük ve ortada", "gizli": "ekrandan çıkar, sonraki sahnede geri girer",
}
FX_DESC = {
    "itis": "kamera sahne boyunca yavaşça yakınlaşır", "kayma": "kamera yatay kayar",
    "parcacik": "sahne başında parçacık patlaması", "sarsinti": "kart ya da damga anında sarsılır",
    "vurgu": "başlığın ikinci satırının altına vurgu şeridi süpürülür",
}

DEFAULT_KOMUR ={"kart": "orta", "yan": "sol", "dev": "kose", "yakin": "buyuk", "ust": "sag", "sinema": "kose"}

# Kömür tek bir global öğe (genişlik 480 px, sol kenardan x ile konumlanır, altta durur).
# konum: (merkez x, ölçek, yön). Sağda duran merkeze bakar (scaleX eksi).
KOMUR_W = 480
KOMUR_POS = {
    "orta": (540, 1.0, 1),
    "sol": (232, 0.8, 1),
    "sag": (700, 0.8, -1),
    "kose": (800, 0.5, -1),
    "buyuk": (540, 1.55, 1),
}
KOMUR_BUYUK_KARTLI = 1.15  # kartlı sahnede dev Kömür kartı örtmesin
OFFSCREEN = 80  # gizli: kenardan bu kadar dışarı

PARTICLES = 16
PARTICLE_COLORS = ("var(--accent)", "var(--ink)", "var(--good, #3ddc84)", "var(--bad, #ff4d4d)")


def layout_of(scene: dict) -> str:
    """Sahnenin etkin düzeni. Geçersiz değer kart'a düşer; görselsiz kart/yan/ust sahne yakin görünür."""
    lay = scene.get("layout")
    if lay not in LAYOUTS:
        lay = "kart"
    if lay == "sinema" and has_cinema_media(scene):
        return lay
    if lay == "dev":
        return lay
    if lay == "yakin" or scene.get("visual", "none") == "none":
        return "yakin"
    return lay


def has_cinema_media(scene: dict) -> bool:
    """Sinema yalnız gerçek resim/video ile çalışır; görsel üretilemezse sahne normal düzene düşer."""
    support = scene.get("support")
    return isinstance(support, dict) and support.get("kind") in ("image", "video")


def has_card(scene: dict) -> bool:
    return layout_of(scene) in ("kart", "yan", "ust")


def auto_shots(scene: dict) -> list[dict]:
    """Aynı görselde en fazla beş kadraj; varsa kesmeyi kelime başına yasla."""
    duration = scene.get('speech', scene.get('dur', 0))
    count = max(1, min(5, round(duration / 2.5)))
    if duration / count > 3 and count < 5:
        count += 1
    if duration / count < 2 and count > 1:
        count -= 1
    step = min(2.5, duration / count)
    shots = []
    for i in range(count):
        at = i * step
        if i:
            low = shots[-1]['at'] + 2
            high = min(shots[-1]['at'] + 3, duration - 2 * (count - i))
            at = max(low, min(at, high))
            candidates = [w[1] - scene.get('start', 0) for w in scene.get('wt', ())
                          if low <= w[1] - scene.get('start', 0) <= high]
            if candidates:
                at = min(candidates, key=lambda t: abs(t - at))
        shots.append({'at': round(at, 4), 'x': (25, 50, 75)[i % 3], 'y': 50,
                      'scale': round(1.15 + .2 * i / max(1, count - 1), 4)})
    return shots


def second_cut(scene: dict) -> float | None:
    """İkinci resme geçiş (sahne içi sn): sahnenin ortasına en yakın kadraj kesmesi; kadraj yoksa ortası."""
    if not (scene.get('support') or {}).get('second_src'):
        return None
    middle = scene.get('speech', scene.get('dur', 0)) / 2
    cuts = [shot['at'] for shot in shots_of(scene)[1:]]
    return round(min(cuts, key=lambda t: abs(t - middle)) if cuts else middle, 4)


def shots_of(scene: dict) -> list[dict]:
    support = scene.get('support') or {}
    if 'shots' in support:
        return support['shots']
    return auto_shots(scene) if layout_of(scene) == 'sinema' else []


def fx_of(scene: dict) -> list[str]:
    """Geçerli efektler, en fazla MAX_FX (denetim fazlasını zaten hata sayar)."""
    fx = scene.get("fx")
    if not isinstance(fx, list):
        return []
    return [f for f in fx if f in FX][:MAX_FX]


def komur_pos(scene: dict) -> str:
    pos = scene.get("komur")
    return pos if pos in KOMUR else DEFAULT_KOMUR[layout_of(scene)]


def komur_active(scenes: list[dict]) -> bool:
    """Kömür konum hareketi yalnız bir sahne düzen ya da konum isterse devreye girer."""
    return any(s.get("layout") or s.get("komur") or s.get('blocking') for s in scenes)


def engine_active(scenes: list[dict]) -> bool:
    return any(s.get("layout") or s.get("komur") or s.get("fx") for s in scenes)


def komur_state(scene: dict, prev: tuple[float, float, int]) -> tuple[float, float, int]:
    """Sahne başında Kömür'ün hedefi: (x, ölçek, yön). gizli: önceki ölçekle en yakın kenarın dışına."""
    pos = komur_pos(scene)
    cx0, sc0, flip0 = prev
    if pos == "gizli":
        right = cx0 >= 540
        return ((1080 + OFFSCREEN + KOMUR_W / 2) if right else (-OFFSCREEN - KOMUR_W / 2), sc0, flip0)
    cx, sc, flip = KOMUR_POS[pos]
    if pos == "buyuk" and has_card(scene):
        sc = KOMUR_BUYUK_KARTLI
    return (cx, sc, flip)


def seed_of(sid: str) -> int:
    return zlib.crc32(str(sid).encode("utf-8")) or 1


def particles(sid: str) -> list[dict]:
    """Sahne kimliğinden tohumlanan parçacıklar (rastgelelik yok: aynı id hep aynı sonuç)."""
    state = seed_of(sid)

    def rnd() -> float:  # xorshift32
        nonlocal state
        state ^= (state << 13) & 0xFFFFFFFF
        state ^= state >> 17
        state ^= (state << 5) & 0xFFFFFFFF
        return state / 0xFFFFFFFF

    import math
    out = []
    for k in range(PARTICLES):
        ang = (k + rnd() * 0.8) / PARTICLES * 2 * math.pi
        dist = 280 + rnd() * 360
        out.append({
            "dx": round(math.cos(ang) * dist), "dy": round(math.sin(ang) * dist),
            "size": 16 + round(rnd() * 20), "round": rnd() < 0.6,
            "color": PARTICLE_COLORS[(k + seed_of(sid)) % len(PARTICLE_COLORS)],
            "delay": round(rnd() * 0.12, 2),
        })
    return out


# ---- sahne olay zamanları (build.py animasyonları ve sfx.py ortak kullanır; tek kaynak) ----
CARD_FIRST = {"models": 0.42, "chat": 0.45, "skills": 0.35}  # kart, ilk içeriğiyle gelsin


def card_visual(scene: dict) -> str:
    """Kartlı düzende sahnenin görseli, aksi halde "none"."""
    return scene["visual"] if has_card(scene) else "none"


def card_time(scene: dict) -> float:
    """Kartın geliş zamanı (yalnız kartlı sahne için anlamlı)."""
    t, sp, v = scene["start"], scene["speech"], card_visual(scene)
    if v == "ask":  # uzun sahnede kart en geç 1,2 sn'de gelsin
        return t + min(sp * 0.3, 1.2) - 0.3
    first = CARD_FIRST.get(v)
    return t + sp * first - 0.3 if first else t + 0.25


def shake_time(scene: dict) -> float:
    """Sarsıntı anı: kartsız sahnede başlık, kartlıda kart yerleşince (lie: damga vurulunca)."""
    t, sp, v = scene["start"], scene["speech"], card_visual(scene)
    if v == "none":
        return t + 0.6
    return t + sp * 0.72 + 0.3 if v == "lie" else card_time(scene) + 0.5


def vs_b_time(scene: dict) -> float:
    """vs görselinde b tarafının geldiği an."""
    return scene["start"] + scene["speech"] * 0.5
