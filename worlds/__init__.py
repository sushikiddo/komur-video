"""Görsel dünyalar: her video scenes.json'daki "world" ile birini seçer.

build.py'deki CSS tabandır ve "gece" dünyasının görünümüdür. Diğer dünyalar
bu tabanın üstüne kendi kurallarını ekler (sonra gelen kural kazanır).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import importlib


@dataclass(frozen=True)
class Font:
    family: str  # CSS'teki aile adı
    stem: str  # assets/fonts/<stem>-latin.woff2 ve <stem>-latin-ext.woff2
    weight: str = "400"  # "400" ya da "400 900"


# Bugünkü görünümün giriş animasyonları (build.py'den birebir)
GECE_MOTION = {
    "l1": '{y: 80, opacity: 0, duration: 0.35, ease: "back.out(2)"}',
    "l2": '{y: 80, opacity: 0, scale: 0.8, duration: 0.4, ease: "back.out(2)"}',
    "card": '{y: 120, opacity: 0, duration: 0.4, ease: "power3.out"}',
}


@dataclass(frozen=True)
class World:
    id: str
    name: str  # arayüzde görünen ad
    desc: str  # yazar istemindeki tek satırlık tarif
    fonts: tuple[Font, ...] = ()
    css: str = ""  # tabandan sonra eklenen kurallar
    motion: dict = field(default_factory=lambda: dict(GECE_MOTION))
    transition: str = "none"
    decor: str = ""  # .dots'tan hemen sonra gelen süs HTML'i
    accessory: str = ""  # Kömür SVG'sine eklenen parça (400x430 viewBox)
    # başlık satırlarının (l1, l2) tek satıra sığan harf sayısı; tarayıcıda ölçüldü (%94 pay).
    # Daha uzun satır build.py'de zoom ile küçülür, iki satıra taşıp kartın altında kalmaz.
    head_chars: tuple[int, int] = (20, 17)


# build.py'deki Google Fonts alt kümeleriyle aynı aralıklar (Türkçe ı latin'de, ğ ş İ latin-ext'te)
LATIN = ("U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, "
         "U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD")
LATIN_EXT = ("U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, "
             "U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF")


def font_face_css(fonts) -> str:
    out = []
    for f in fonts:
        for sub, rng in (("latin", LATIN), ("latin-ext", LATIN_EXT)):
            out.append(f'@font-face {{ font-family: "{f.family}"; font-weight: {f.weight}; font-display: block;\n'
                       f'        src: url("assets/fonts/{f.stem}-{sub}.woff2") format("woff2"); unicode-range: {rng}; }}')
    return "\n      ".join(out)


# Sahne geçişleri: #fx örtüsü (tam ekran) üzerinde, yeni sahnenin başlangıcı t etrafında.
FX_CSS = ("#fx { position: absolute; inset: 0; z-index: 30; pointer-events: none; opacity: 0;"
          " background: var(--fx, #ffffff); }")


def _fx(kind: str, t: float, sid: str) -> list[str]:
    a = round(t - 0.08, 2)
    if kind == "flash":
        return [f'tl.to("#fx", {{opacity: 1, duration: 0.08}}, {a:.2f});',
                f'tl.to("#fx", {{opacity: 0, duration: 0.3}}, {t:.2f});']
    if kind in ("wipe", "page"):  # örtü bir yandan girip ekranı kapatır, öbür yandan çıkar
        ax = "xPercent" if kind == "wipe" else "yPercent"
        sign = -1 if kind == "wipe" else 1
        return [f'tl.set("#fx", {{opacity: 1, {ax}: {sign * 100}}}, {t - 0.22:.2f});',
                f'tl.to("#fx", {{{ax}: 0, duration: 0.22, ease: "power2.in"}}, {t - 0.22:.2f});',
                f'tl.to("#fx", {{{ax}: {-sign * 100}, duration: 0.26, ease: "power2.out"}}, {t:.2f});',
                f'tl.set("#fx", {{opacity: 0, {ax}: {sign * 100}}}, {t + 0.27:.2f});']
    if kind == "static":
        steps = [(0.0, 1), (0.05, 0.35), (0.1, 0.9), (0.16, 0.5), (0.22, 0)]
        return [f'tl.to("#fx", {{opacity: {o}, duration: 0.04}}, {t - 0.1 + d:.2f});' for d, o in steps]
    if kind == "glitch":
        return [f'tl.to("#fx", {{opacity: 0.85, duration: 0.03}}, {a:.2f});',
                f'tl.to("#fx", {{opacity: 0, duration: 0.12}}, {t + 0.04:.2f});',
                f'tl.fromTo("{sid}", {{x: -26, skewX: 8}}, {{x: 0, skewX: 0, duration: 0.24, ease: "steps(5)"}}, {t:.2f});']
    if kind == "iris":
        return [f'tl.set("#fx", {{opacity: 1, clipPath: "circle(0% at 50% 50%)"}}, {t - 0.22:.2f});',
                f'tl.to("#fx", {{clipPath: "circle(80% at 50% 50%)", duration: 0.22, ease: "power2.in"}}, {t - 0.22:.2f});',
                f'tl.to("#fx", {{clipPath: "circle(0% at 50% 50%)", duration: 0.25, ease: "power2.out"}}, {t:.2f});',
                f'tl.set("#fx", {{opacity: 0}}, {t + 0.26:.2f});']
    if kind == "zoom":
        return [f'tl.fromTo("{sid}", {{scale: 1.18, opacity: 0}}, {{scale: 1, opacity: 1, duration: 0.35, ease: "power3.out"}}, {t:.2f});']
    raise KeyError(kind)


def transition_js(kind: str, scenes: list[tuple[float, str]]) -> str:
    """Her sahne başında (ilki hariç) geçiş animasyonu. Bilinmeyen tür KeyError."""
    if kind == "none":
        return ""
    if kind not in TRANSITIONS:
        raise KeyError(kind)
    return "\n      ".join(line for t, sid in scenes[1:] for line in _fx(kind, t, sid))


TRANSITIONS = ("none", "flash", "wipe", "static", "glitch", "iris", "page", "zoom")


# gece dışındaki her dünyanın ortak tabanı: güvenli alana uyan yerleşim (sağdan 160 px boş)
# ve build.py'deki sabit renklerin değişkene bağlanması. Varsayılanlar gece renkleri;
# dünya kendi :root'unda bunları değiştirir.
WORLD_BASE = """:root { --line: #cfc6b2; --soft: #d9d2c2; --muted-ink: #6b6f7a; --pill-1: #2f8f6b; --pill-2: #3a6fd8;
        --pill-3: #b2442e; --pill-ink: #fff; --on-ink: #0d3320; --off: #5b6478; --off-ink: #fff; --bubble: #3a6fd8;
        --bubble-ink: #fff; --paper: #fff; --accent-ink: #151821; --ok-ink: #2f8f6b; --sub-bg: #000000cc; --sub-ink: #fff;
        --radius: 34px; }
      .head { left: 60px; right: 160px; }
      .card { left: 60px; right: 160px; border-radius: var(--radius); }
      .sub { left: 60px; right: 160px; top: 1300px; }
      .sub span { background: var(--sub-bg); color: var(--sub-ink); }
      .meter-track { background: var(--soft); } .meter-days { color: var(--muted-ink); }
      .models .row + .row { border-top-color: var(--line); }
      .m { color: var(--pill-ink); } .haiku { background: var(--pill-1); } .sonnet { background: var(--pill-2); }
      .opus { background: var(--pill-3); }
      .agent.on { color: var(--on-ink); } .agent.off { background: var(--off); color: var(--off-ink); }
      .bubble { background: var(--bubble); color: var(--bubble-ink); }
      .doc { background: var(--paper); color: var(--card-ink); } .doc i { background: var(--soft); }
      .ai { background: var(--paper); }
      .sk span, .li span { color: var(--accent-ink); }
      .sk-note, .note { color: var(--ok-ink); } .note.bad { color: var(--bad); }
      .list-title { color: var(--muted-ink); }"""


def world_css(w: World) -> str:
    """Tabandan sonra eklenecek CSS (gece için boş: çıktı birebir aynı kalır)."""
    if w.id == "gece":
        return ""
    parts = [font_face_css(w.fonts)] if w.fonts else []
    parts.append(WORLD_BASE)
    if w.transition != "none":
        parts.append(FX_CSS)
    if w.css:
        parts.append(w.css.strip())
    return "".join("\n      " + p for p in parts)


# Liste sırası = arayüz ve istemdeki sıra
ORDER = [
    "gece",
    "terminal",
    "defter",
    "neon",
    "teknik",
    "gazete",
    "tuptv",
    "cizgiroman",
    "uzay",
    "karatahta",
    "vaporwave",
    "piksel",
    "poster",
    "pano",
    "papirus",
    "kraft",
    "laboratuvar",
    "sinema",
    "japon",
    "grafiti",
    "okyanus",
]

WORLDS: dict[str, World] = {}
for _id in ORDER:
    WORLDS[_id] = importlib.import_module(f"worlds.{_id}").WORLD

# Eski modüller ve sıraları aynı kalır; ek seçenekler tek, bağımsız modülde.
from worlds.extra import EXTRA_WORLDS  # noqa: E402

for _world in EXTRA_WORLDS:
    ORDER.append(_world.id)
    WORLDS[_world.id] = _world


def get(world_id: str | None) -> World:
    """None -> gece; bilinmeyen kimlik KeyError."""
    return WORLDS[world_id or "gece"]
