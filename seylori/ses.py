"""Anlatıcı sesi: ElevenLabs (Seylori'ye en yakın bulunan Türkçe ses) + gerçek sessizlik ölçümüyle es düzeltme.

Seylori ölçümü (Neon, 2026-12-15): ~120 kelime/dk, cümle arası 0,25–0,45 sn, alıntı öncesi 0,55–0,65 sn.
Kullanım: ELEVENLABS_API_KEY=... python3 -m seylori.ses <hikaye klasörü> [--yeni]
Çıktı: ses-ham.mp3/json (ElevenLabs'in kendisi), ses.mp3/json (esleri düzeltilmiş, kelime zamanlarıyla).
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import sayi  # noqa: E402

VOICE = {
    'voice_id': 'fXhoW006nc5Wf8xkGVSy',   # "Yunus – Soft and Natural" (ElevenLabs kütüphanesi), Astra 9,1/10 benzerlik
    'model_id': 'eleven_v4',
    'voice_settings': {'stability': 0.38, 'similarity_boost': 0.8, 'style': 0.18, 'speed': 1.0, 'use_speaker_boost': True},
}
SENTENCE_GAP = 0.38   # cümle sonu
COMMA_GAP = 0.22      # virgül
QUOTE_GAP = 0.62      # alıntıdan hemen önce
FINAL_GAP = 0.55      # son cümleden önce (vuruş için nefes)
SENTENCE_MIN = 0.30   # cümle sonu en az
INNER_GAP = 0.16      # cümle içi boşluk (yalnız gerçekten sessizse kısalır)
SILENCE_DB = -40.0


def _key() -> str:
    """Önce ortam değişkeni; yoksa uygulamanın kullandığı yol (proje kökündeki .env)."""
    key = os.environ.get('ELEVENLABS_API_KEY', '').strip()
    if key:
        return key
    import build
    return build._eleven_key()


def spoken(text: str) -> str:
    """Ekrandaki metinden seslendirilecek metin: tırnaklar atılır, rakamlar sözcüğe çevrilir."""
    flat = ' '.join(line.strip() for line in text.splitlines() if line.strip())
    return sayi.spoken(re.sub(r'[“”"]', '', flat))


def _words(al: dict) -> list[dict]:
    words, cur = [], None
    for ch, s, e in zip(al['characters'], al['character_start_times_seconds'], al['character_end_times_seconds']):
        if ch.isspace():
            cur = None
            continue
        if cur is None:
            cur = {'w': '', 's': s, 'e': e}
            words.append(cur)
        cur['w'] += ch
        cur['e'] = e
    return words


def synth(text: str, mp3: Path, voice: dict = VOICE) -> list[dict]:
    body = {'text': text, 'model_id': voice['model_id'], 'language_code': 'tr', 'voice_settings': voice['voice_settings']}
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice['voice_id']}/with-timestamps?output_format=mp3_44100_128",
        data=json.dumps(body).encode(), headers={'xi-api-key': _key(), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f'ElevenLabs hatası {e.code}: {e.read()[:300].decode(errors="replace")}')
    mp3.write_bytes(base64.b64decode(d['audio_base64']))
    return _words(d['alignment'])


def _rms_db(mp3: Path, a: float, b: float) -> float:
    """[a,b] aralığının ortalama ses düzeyi (dB); sessizlik doğrulaması için."""
    if b - a < 0.02:
        return -99.0
    out = subprocess.run(['ffmpeg', '-hide_banner', '-ss', f'{a:.3f}', '-t', f'{b - a:.3f}', '-i', str(mp3),
                          '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = re.search(r'mean_volume: (-?[\d.]+) dB', out)
    return float(m.group(1)) if m else -99.0


def tighten(raw_mp3: Path, words: list[dict], out_mp3: Path, quote_after: int | None) -> list[dict]:
    """Kelime araları hedef süreye çekilir: fazla sessizlik (gerçekten sessizse) kısalır,
    cümle sonu / alıntı öncesi / son cümle öncesi kısa kalan es uzatılır."""
    last_sentence = max((i for i in range(len(words) - 1) if words[i]['w'].endswith(('.', '?', '!', '…'))), default=None)
    edits = []  # (zaman, fark): fark<0 -> [zaman, zaman-fark] silinir, fark>0 -> zamana sessizlik eklenir
    for i in range(len(words) - 1):
        a, b = words[i]['e'], words[i + 1]['s']
        gap = b - a
        w = words[i]['w']
        lo = 0.0
        if quote_after is not None and i == quote_after:
            target = lo = QUOTE_GAP
        elif i == last_sentence:
            target = lo = FINAL_GAP
        elif w.endswith(('.', '?', '!', '…')):
            target, lo = SENTENCE_GAP, SENTENCE_MIN
        elif w.endswith((',', ';', ':')):
            target = COMMA_GAP
        else:
            target = INNER_GAP
        mid = a + min(gap, target) / 2
        if gap > target + 0.04 and _rms_db(raw_mp3, a + 0.03, b - 0.03) < SILENCE_DB:
            edits.append((mid, -(gap - target)))
        elif lo and gap < lo - 0.04:
            edits.append((a + gap / 2, lo - gap))
    pieces, t, k = [], 0.0, 0
    segs = []
    for at, d in edits:
        segs.append(('a', t, at))
        if d < 0:
            t = at - d
        else:
            segs.append(('s', d))
            t = at
    segs.append(('a', t, None))
    for seg in segs:
        if seg[0] == 'a':
            trim = f'atrim=start={seg[1]:.4f}' + (f':end={seg[2]:.4f}' if seg[2] is not None else '')
            pieces.append(f'[0]{trim},asetpts=N/SR/TB[k{k}]')
        else:
            pieces.append(f'anullsrc=r=44100:cl=mono,atrim=0:{seg[1]:.4f}[k{k}]')
        k += 1
    fc = ';'.join(pieces) + ';' + ''.join(f'[k{j}]' for j in range(k)) + f'concat=n={k}:v=0:a=1[o]'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(raw_mp3), '-filter_complex', fc, '-map', '[o]',
                    '-ac', '1', '-ar', '44100', '-c:a', 'libmp3lame', '-b:a', '192k', str(out_mp3)], check=True)

    def shift(x: float) -> float:
        delta = 0.0
        for at, d in edits:
            if d < 0 and x > at:
                delta -= min(-d, x - at)
            elif d > 0 and x >= at:
                delta += d
        return x + delta

    return [{'w': w['w'], 's': round(shift(w['s']), 3), 'e': round(shift(w['e']), 3)} for w in words]


def run(folder: Path, fresh: bool = False) -> dict:
    h = json.loads((folder / 'hikaye.json').read_text(encoding='utf-8'))
    raw_mp3, raw_json = folder / 'ses-ham.mp3', folder / 'ses-ham.json'
    if fresh or not raw_mp3.exists():
        words = synth(spoken(h['metin']), raw_mp3)
        raw_json.write_text(json.dumps(words, ensure_ascii=False), encoding='utf-8')
    words = json.loads(raw_json.read_text(encoding='utf-8'))
    # alıntıdan önceki kelime: metinde tırnakla başlayan satırın bir öncesi
    lines = [l.strip() for l in h['metin'].splitlines() if l.strip()]
    quote_after = None
    count = 0
    for line in lines:
        n = len(spoken(line).split())
        if line.startswith(('"', '“')) and count:
            quote_after = count - 1
            break
        count += n
    tight = tighten(raw_mp3, words, folder / 'ses.mp3', quote_after)
    (folder / 'ses.json').write_text(json.dumps(tight, ensure_ascii=False), encoding='utf-8')
    dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                         '-of', 'csv=p=0', str(folder / 'ses.mp3')]).decode())
    return {'kelime': len(tight), 'sure': round(dur, 2), 'kelime_dk': round(len(tight) / dur * 60, 1),
            'ham_sure': round(words[-1]['e'], 2), 'alinti_oncesi_kelime': words[quote_after]['w'] if quote_after is not None else None}


if __name__ == '__main__':
    print(run(Path(sys.argv[1]).resolve(), fresh='--yeni' in sys.argv))
