"""Ses efektleri: sahne zamanlarından deterministik olay listesi [(dosya, saniye, kazanç dB)].

Yalnız kökte "music" varsa ya da "sfx": true ise çalışır; "sfx": false hepsini kapatır; sahnede "sfx": false o
sahneyi susturur. Böylece müziksiz eski videolar yeniden üretilince aynı çıkar.
"""
from __future__ import annotations

import layouts
import direction

SFX_DIR = "assets/sfx"
GAIN_DB = {  # sesin (-14 LUFS) altında; dosyaların kendi seviyesine göre ayarlı
    "whoosh-short.mp3": -14.0, "whoosh.mp3": -14.0, "pop.mp3": -14.0, "riser.mp3": -14.0,
    "impact-bass-1.mp3": -14.0, "sparkle.mp3": -14.0, "chime.mp3": -14.0, "click-soft.mp3": -14.0,
}
# kural tablosu: olay -> dosya
FIRST_SCENE = "pop.mp3"  # ilk sahne başlangıcı
TRANSITION = "whoosh-short.mp3"  # sahne geçişi (ilk sahne hariç)
FX_SOUND = {"sarsinti": "impact-bass-1.mp3", "parcacik": "sparkle.mp3"}
VS_SOUND = "whoosh.mp3"  # vs: b tarafı gelince
LAST_SCENE = "chime.mp3"  # son sahne (kapanış)
FIRST_AT = 0.05  # ilk sahnede pop (sn)
PARTICLE_AT = 0.05  # parçacık patlaması sahne başından sonra (build.fx_js ile aynı)
CHIME_DELAY = 0.3  # kapanış çanı, son sahne başından sonra


def enabled(cfg: dict) -> bool:
    if cfg.get("sfx") is False:
        return False
    return bool(cfg.get("music")) or cfg.get("sfx") is True


def events(cfg: dict) -> list[tuple[str, float, float]]:
    """Etkin sahnelerin ses efekti olayları, zamana göre sıralı."""
    if not enabled(cfg):
        return []
    scenes, out = cfg["scenes"], []
    for i, s in enumerate(scenes):
        if s.get("sfx") is False:
            continue
        t = s["start"]
        if s.get('stage'):
            # Acting has sound only when a visible object causes it, not on every cut.
            stage=s['stage'];_,cue,reveal,_=direction.beats(s)
            if stage.get('action')=='enter' and stage.get('prop')=='rocket':
                out.append(('whoosh.mp3',reveal))
            elif stage.get('action')=='try' and stage.get('prop') in ('wall','lamp','phone'):
                out.append(('click-soft.mp3',cue))
            continue
        out.append((FIRST_SCENE, FIRST_AT) if i == 0 else (TRANSITION, t))
        fx = layouts.fx_of(s)
        if "parcacik" in fx:
            out.append((FX_SOUND["parcacik"], t + PARTICLE_AT))
        if "sarsinti" in fx:
            out.append((FX_SOUND["sarsinti"], layouts.shake_time(s)))
        if s.get("visual") == "vs" and layouts.has_card(s):
            out.append((VS_SOUND, layouts.vs_b_time(s)))
        if i == len(scenes) - 1:
            out.append((LAST_SCENE, t + CHIME_DELAY))
    out.sort(key=lambda e: e[1])
    return [(f, round(t, 3), GAIN_DB[f]) for f, t in out]
