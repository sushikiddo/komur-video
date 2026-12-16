"""Instagram uygulamasında aranacak Seylori tarzı müzik önerileri.

Müzik videoya gömülmez; paylaşırken Instagram'ın kütüphanesinden seçilir (web'de müzik seçeneği yok).
Liste sözsüz, melankolik piyano/ambient/post-rock parçalarıdır. Seylori'nin müziği de böyle:
davulsuz ya da çok yumuşak davullu. Instagram kütüphanesinde bulunmaları kesin değildir; bulunmazsa
aynı sanatçının başka sakin bir parçası ya da "arama" sorgusu kullanılır.
"""
from __future__ import annotations

ONERILER = (
    {"ad": "Experience", "sanatci": "Ludovico Einaudi", "not": "yükselen piyano ve yaylı, kırılma anına iyi oturur"},
    {"ad": "On the Nature of Daylight", "sanatci": "Max Richter", "not": "ağır yaylı, hüzünlü ve ciddi"},
    {"ad": "Comptine d'un autre été", "sanatci": "Yann Tiersen", "not": "sade piyano, nostalji"},
    {"ad": "Saman", "sanatci": "Ólafur Arnalds", "not": "yalın piyano, iç ses"},
    {"ad": "Nuvole Bianche", "sanatci": "Ludovico Einaudi", "not": "akan piyano, özlem"},
    {"ad": "Opus 23", "sanatci": "Dustin O'Halloran", "not": "kırılgan piyano, yalnızlık"},
    {"ad": "Says", "sanatci": "Nils Frahm", "not": "yavaş açılan synth, düşünceli"},
    {"ad": "Gymnopédie No. 1", "sanatci": "Erik Satie", "not": "dingin, felsefi"},
    {"ad": "Near Light", "sanatci": "Ólafur Arnalds", "not": "yumuşak ritim, umutlu hüzün"},
    {"ad": "Avril 14th", "sanatci": "Aphex Twin", "not": "kısa, içten piyano"},
    {"ad": "Una Mattina", "sanatci": "Ludovico Einaudi", "not": "sakin, kabulleniş"},
    {"ad": "Time", "sanatci": "Hans Zimmer", "not": "büyüyen final, güçlü kapanış"},
)
ARAMA = "sad piano"


def sec(son: list[list[str]] | None = None, n: int = 3) -> list[dict]:
    """Son videolarda önerilmeyen parçaları sırayla verir; hepsi önerildiyse en eski önerilenler gelir."""
    gecmis = [ad for liste in (son or []) for ad in liste]
    son_gorulme = {ad: i for i, ad in enumerate(gecmis)}
    sirali = sorted(ONERILER, key=lambda o: (o["ad"] in son_gorulme, son_gorulme.get(o["ad"], -1)))
    return [dict(o) for o in sirali[:n]]
