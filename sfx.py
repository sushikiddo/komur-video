"""Ses efektleri: sahne zamanlarından deterministik olay listesi [(dosya, saniye, kazanç dB)].

Yalnız kökte "music" varsa ya da "sfx": true ise çalışır; "sfx": false hepsini kapatır; sahnede "sfx": false o
sahneyi susturur. Böylece müziksiz eski videolar yeniden üretilince aynı çıkar.
"""
from __future__ import annotations

import layouts
import direction
import math
from pathlib import Path

import narration
import supporting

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


def designed(cfg):
    return isinstance(cfg.get('sound_design'),dict) and cfg['sound_design'].get('enabled') is True


def anchors(scene):
    if scene.get('stage'):
        _, cue, reveal, _ = direction.beats(scene)
        return cue, reveal
    support = scene.get('support', {})
    start = scene.get('start', 0)
    span = scene.get('dur', 1)
    return (supporting.word_time(scene, support.get('at_word'), span*.22),
            supporting.word_time(scene, support.get('reveal_word'), span*.62))


def _ambience_file(src, root):
    if not isinstance(src,str) or not src.startswith('assets/support/') or '\\' in src or ':' in src:
        raise ValueError('Ambiyans assets/support altında yerel ses olmalı.')
    base=Path(root).resolve()
    file=base/src
    if any(part.is_symlink() for part in [file,*file.parents] if part!=base.parent):
        raise ValueError('Ambiyans bağlantı kullanamaz.')
    file=file.resolve()
    if not file.is_relative_to(base/'assets/support') or not file.is_file() or file.suffix.lower() not in ('.mp3','.wav','.m4a'):
        raise ValueError('Ambiyans için içe aktarılmış MP3/WAV/M4A seç.')
    return file


def validate(cfg, root=Path(__file__).resolve().parent):
    errors=[]
    if not isinstance(cfg,dict):
        return errors
    if 'sound_design' in cfg:
        design=cfg['sound_design']
        if not isinstance(design,dict) or type(design.get('enabled')) is not bool or set(design)-{'enabled','ambience'}:
            return ['HATA: sound_design enabled true/false ve isteğe bağlı ambience içermeli.']
        ambience=design.get('ambience')
        if ambience is not None:
            try:
                if not isinstance(ambience,dict) or set(ambience)-{'src','volume_db'}:
                    raise ValueError('Ambiyans src/volume_db nesnesi olmalı.')
                _ambience_file(ambience.get('src'),root)
                db=ambience.get('volume_db',-32)
                if type(db) not in (int,float) or not math.isfinite(db) or not -60<=db<=-18:
                    raise ValueError('Ambiyans -60 ile -18 dB aralığında olmalı.')
            except (ValueError,OSError) as exc:
                errors.append('HATA: '+str(exc))
    scenes=cfg.get('scenes',[])
    for scene in scenes if isinstance(scenes,list) else []:
        if not isinstance(scene,dict) or 'sound' not in scene: continue
        sound=scene['sound']; sid=scene.get('id','?')
        if not isinstance(sound,dict) or set(sound)-{'quiet','accent','at_word'}:
            errors.append(f'HATA: [{sid}] sound quiet/accent/at_word nesnesi olmalı.');continue
        if 'quiet' in sound and type(sound['quiet']) is not bool:
            errors.append(f'HATA: [{sid}] quiet true/false olmalı.')
        if 'accent' in sound and sound['accent'] not in ('contact','reveal'):
            errors.append(f'HATA: [{sid}] accent contact/reveal olmalı.')
        if 'at_word' in sound and (type(sound['at_word']) is not int or not 1<=sound['at_word']<=len(narration.words(scene.get('text','')))):
            errors.append(f'HATA: [{sid}] sound.at_word konuşulan kelime numarası olmalı.')
    return errors


def soundtrack(cfg, root):
    """Resolved local inputs for the mixer. Missing effects stay absent, never invented."""
    import music
    root=Path(root)
    if not designed(cfg):
        return {'events':[(root/SFX_DIR/name,at,gain) for name,at,gain in events(cfg)
                          if (root/SFX_DIR/name).is_file()],
                'ambience':None,'ambience_db':-32.0,'quiet':[]}
    errors=validate(cfg,root)
    if errors: raise ValueError('\n'.join(errors))
    out=[]
    if cfg.get('sfx') is not False:
        for scene in cfg.get('scenes',[]):
            if scene.get('sfx') is False: continue
            sound=scene.get('sound',{})
            accent=sound.get('accent')
            stage=scene.get('stage',{})
            prop,action=stage.get('prop'),stage.get('action')
            file=None
            if accent=='contact' and action in ('try','resolve') and prop in ('lamp','phone','wall','switch','gear','magnet','scale'):
                file='click-soft.mp3'
            elif accent=='reveal' and action=='enter' and prop=='rocket': file='whoosh.mp3'
            elif accent=='reveal' and action=='resolve': file='chime.mp3'
            if file and (root/SFX_DIR/file).is_file():
                cue,reveal=anchors(scene)
                at=supporting.word_time(scene,sound.get('at_word'),(cue if accent=='contact' else reveal)-scene['start'])
                out.append((root/SFX_DIR/file,round(at,3),-20.0))
    ambience=cfg['sound_design'].get('ambience')
    return {'events':sorted(out,key=lambda e:e[1]),
            'ambience':_ambience_file(ambience['src'],root) if ambience else None,
            'ambience_db':ambience.get('volume_db',-32.0) if ambience else -32.0,
            'quiet':music.score(cfg)}
