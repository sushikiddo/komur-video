"""Arka plan müziği: HeyGen kataloğundan parça seçme/önbellek ve son karışımın ffmpeg filtre grafiği.

scenes.json kökü: "music": {"mood": "<İngilizce arama sorgusu>", "volume_db": -20 (isteğe bağlı), "id", "name"}.
Hiçbir hata render'ı düşürmez: UYARI basılır, video müziksiz çıkar.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# ---- ayarlar ----
MUSIC_DB = -20.0  # konuşma altındaki müzik seviyesi (dB, -14 LUFS sese göre)
PAUSE_LIFT_DB = 4.0  # duraklarda müzik bu kadar yükselir (ducking bırakınca)
DUCK_THRESHOLD = 0.05  # sidechain eşiği (ses genliği)
DUCK_RATIO = 2.0
DUCK_ATTACK_MS = 30
DUCK_RELEASE_MS = 600
FADE_IN = 0.8
FADE_OUT = 2.0
LOOP_XFADE = 3.0  # parça videodan kısaysa döngü bindirmesi (sn)
FETCH_TIMEOUT = 120
LOUDNORM = "loudnorm=I=-14:TP=-1.5:LRA=11"


def start_offset(slug: str, track_len: float, video_len: float) -> float:
    """Parçada başlangıç noktası: crc32(slug) ile deterministik, aynı parça videolara göre farklı bölümden başlar."""
    room = max(0.0, track_len - video_len)
    if room <= 0:
        return 0.0
    return (zlib.crc32(slug.encode("utf-8")) % int(room * 1000)) / 1000


def loop_count(video_len: float, track_len: float, xfade: float = LOOP_XFADE) -> int:
    """Parçayı acrossfade ile kaç kez ardı ardına koyunca videoyu doldurur."""
    if track_len >= video_len:
        return 1
    return max(2, math.ceil((video_len - xfade) / (track_len - xfade)))


def _write_back(scenes_path: Path, cfg: dict) -> None:
    """music.id/name'i kök scenes.json'a yazar (pipeline commit'i yasak listesini bundan okur)."""
    raw = Path(scenes_path).read_text(encoding="utf-8")
    data = json.loads(raw)
    data["music"] = {**(data.get("music") or {}), **{k: cfg["music"][k] for k in ("id", "name") if k in cfg["music"]}}
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if "\r\n" in raw:
        text = text.replace("\n", "\r\n")
    if raw.endswith("\n"):
        text += "\r\n" if "\r\n" in raw else "\n"
    Path(scenes_path).write_bytes(text.encode("utf-8"))


def ensure_track(cfg: dict, video_len: float, scenes_path, recent_ids: list[str], run=subprocess.run,
                 root: Path = ROOT) -> Path | None:
    """Müzik dosyasının yolu; mood yoksa ya da herhangi bir hata olursa None (hata: UYARI)."""
    m = cfg.get("music")
    if not isinstance(m, dict) or not isinstance(m.get("mood"), str) or not m["mood"].strip():
        return None
    folder = root / "assets" / "music"
    if m.get("id"):
        cached = folder / f"{m['id']}.mp3"
        if cached.exists():
            return cached
    try:
        node = shutil.which("node") or "node"
        cmd = [node, str(root / "tools" / "music_fetch.mjs"), "--query", m["mood"],
               "--exclude", ",".join(recent_ids), "--min-duration", f"{video_len:g}", "--out-dir", str(folder)]
        res = run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=FETCH_TIMEOUT)
        if res.returncode != 0:
            raise RuntimeError((res.stderr or res.stdout or "bilinmeyen hata").strip()[-200:])
        info = json.loads((res.stdout or "").strip().splitlines()[-1])
        path = Path(info["path"])
        if not path.exists():
            raise RuntimeError("indirilen dosya yok")
        m["id"], m["name"] = info["id"], info.get("name", "")
        _write_back(scenes_path, cfg)
        return path
    except Exception as e:  # noqa: BLE001 - müzik asla render'ı düşürmez
        print(f"UYARI: müzik alınamadı, video müziksiz üretilecek ({e})")
        return None


def _num(x: float) -> str:
    return repr(round(float(x), 3))


def score(cfg):
    """Quiet story beats use the same contact/reveal words as the visible action."""
    import sfx
    if not sfx.designed(cfg):
        return []
    windows = []
    for scene in cfg.get('scenes', []):
        if scene.get('sound', {}).get('quiet') is True:
            start, end = sfx.anchors(scene)
            if end > start:
                windows.append((round(start, 3), round(end, 3), -9.0))
    return sorted(windows)


def _quiet_filter(windows):
    values = []
    for start, end, db in windows or []:
        if not all(type(x) in (int,float) and math.isfinite(x) for x in (start,end,db)) or start<0 or end<=start or not -60<=db<=0:
            raise ValueError('Sessiz hikâye aralığı geçersiz.')
        values.append(f'if(between(t,{_num(start)},{_num(end)}),{10**(db/20):.6f},1)')
    if not values:
        return ''
    expression = values[0]
    for value in values[1:]:
        expression = f'min({expression},{value})'
    return f",volume='{expression}':eval=frame"


def mix_graph(video_len: float, track_len: float | None, offset: float, volume_db: float,
              events: list[tuple[str, float, float]], tail: float = 1.3, *,
              ambience=False, ambience_db=-32.0, quiet=None) -> str | None:
    """
    -filter_complex dizgesi (saf). Girdiler sırayla: 0 = ses, 1 = müzik (track_len varsa), sonra her efekt olayı.
    Müzik yok ve efekt yok -> None (eski tek adımlı komut kullanılır).
    """
    if track_len is None and not events and not ambience:
        return None
    quiet_filter = _quiet_filter(quiet)
    parts = [f"[0:a]{LOUDNORM},apad=pad_dur={tail}" + (",asplit=2[v][vk]" if track_len else "[v]")]
    labels = ["[v]"]
    nxt = 1
    if track_len:
        n = loop_count(video_len, track_len)
        if n == 1:
            src = f"[1:a]atrim=start={_num(offset)}:end={_num(offset + video_len)},asetpts=PTS-STARTPTS"
            parts.append(f"{src},{LOUDNORM}[m]")
        else:
            outs = "".join(f"[m{k}]" for k in range(n))
            parts.append(f"[1:a]{LOUDNORM},asplit={n}{outs}")
            prev = "[m0]"
            for k in range(1, n):
                nm = "[mx]" if k == n - 1 else f"[x{k}]"
                parts.append(f"{prev}[m{k}]acrossfade=d={LOOP_XFADE}:c1=tri:c2=tri{nm}")
                prev = nm
            parts.append(f"[mx]atrim=0:{_num(video_len)},asetpts=PTS-STARTPTS[m]")
        base = volume_db + PAUSE_LIFT_DB
        parts.append(f"[m]afade=t=in:st=0:d={FADE_IN},afade=t=out:st={_num(video_len - FADE_OUT)}:d={FADE_OUT},"
                     f"volume={_num(base)}dB{quiet_filter}[mf]")
        parts.append(f"[mf][vk]sidechaincompress=threshold={DUCK_THRESHOLD}:ratio={DUCK_RATIO}:"
                     f"attack={DUCK_ATTACK_MS}:release={DUCK_RELEASE_MS}:makeup=1[mus]")
        labels.append("[mus]")
        nxt = 2
    for k, (_, t, gain) in enumerate(events):
        ms = int(round(t * 1000))
        parts.append(f"[{nxt + k}:a]volume={_num(gain)}dB,adelay={ms}|{ms}[e{k}]")
        labels.append(f"[e{k}]")
    if ambience:
        if type(ambience_db) not in (int,float) or not math.isfinite(ambience_db) or not -60<=ambience_db<=-18:
            raise ValueError('Ambiyans seviyesi -60 ile -18 dB arasında olmalı.')
        parts.append(f'[{nxt+len(events)}:a]atrim=0:{_num(video_len)},asetpts=PTS-STARTPTS,{LOUDNORM},'
                     f'volume={_num(ambience_db)}dB{quiet_filter},afade=t=in:st=0:d=0.4,'
                     f'afade=t=out:st={_num(max(0,video_len-.5))}:d=0.5[amb]')
        labels.append('[amb]')
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0,{LOUDNORM},"
                 f"atrim=0:{_num(video_len)}[out]")
    return ";".join(parts)


def mix_command(voice, track, sfx_paths, graph: str, out, *, ambience=None) -> list[str]:
    cmd = ["ffmpeg", "-y", "-i", str(voice)]
    if track:
        cmd += ["-i", str(track)]
    for p in sfx_paths:
        cmd += ["-i", str(p)]
    if ambience:
        cmd += ['-stream_loop','-1','-i',str(ambience)]
    return cmd + ["-filter_complex", graph, "-map", "[out]", "-ar", "44100", "-c:a", "aac", "-b:a", "160k", str(out)]
