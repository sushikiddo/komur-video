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


# Liste sırası = arayüz ve istemdeki sıra
ORDER = [
    "gece",
]

WORLDS: dict[str, World] = {}
for _id in ORDER:
    WORLDS[_id] = importlib.import_module(f"worlds.{_id}").WORLD


def get(world_id: str | None) -> World:
    """None -> gece; bilinmeyen kimlik KeyError."""
    return WORLDS[world_id or "gece"]
