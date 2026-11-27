"""Conservative PCM edits and analysis shared by preview, render and mascot acting."""
from __future__ import annotations

from array import array
import math
import subprocess
import sys
import wave

RATE = 44100


def read_pcm(path, rate=RATE):
    proc = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le",
                           "-ar", str(rate), "-ac", "1", "pipe:1"], capture_output=True, check=True)
    pcm = array('h')
    pcm.frombytes(proc.stdout)
    if sys.byteorder != "little":
        pcm.byteswap()
    if not pcm:
        raise ValueError("Ses kaydı boş.")
    return pcm


def write_pcm(path, pcm, rate=RATE):
    data = array('h', pcm)
    if sys.byteorder != "little":
        data.byteswap()
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(data.tobytes())


def silences(pcm, rate=RATE):
    """Only sustained, very quiet runs qualify; breathing/reactions remain untouched."""
    step, threshold = max(1, rate // 100), 104  # 10 ms, peak below -50 dBFS
    runs, start = [], None
    for i in range(0, len(pcm), step):
        quiet = max((abs(v) for v in pcm[i:i+step]), default=0) <= threshold
        if quiet and start is None:
            start = i
        if not quiet and start is not None:
            if (i - start) / rate >= .12:
                runs.append((start / rate, i / rate))
            start = None
    if start is not None and (len(pcm) - start) / rate >= .12:
        runs.append((start / rate, len(pcm) / rate))
    return runs


def safe_cuts(words, max_pause, quiet, protected=()):
    """Remove excess gap time only inside verified silence, with 30 ms safety margins."""
    import re
    cuts = []
    for i, (a, b) in enumerate(zip(words, words[1:])):
        if i in protected:
            continue
        punct = a['w'].rstrip('\"”\')')
        limit = max_pause
        if re.search(r'(…|\.\.\.|[?!])$', punct):
            limit = max(limit, 1.2)
        elif punct.endswith('.'):
            limit = max(limit, .9)
        excess = b['s'] - a['e'] - limit
        if excess <= .06:
            continue
        for start, end in quiet:
            lo, hi = max(start, a['e']) + .03, min(end, b['s']) - .03
            amount = min(excess, hi - lo)
            if amount > .06:
                middle = (lo + hi) / 2
                cuts.append((middle - amount / 2, middle + amount / 2))
                excess -= amount
            if excess <= .06:
                break
    return sorted(cuts)


def quantize_cuts(cuts, rate=RATE):
    return [(round(a * rate) / rate, round(b * rate) / rate) for a,b in cuts]


def shift_time(t, cuts):
    return t - sum(max(0, min(t, b) - a) for a,b in cuts if a < t)


def cut_pcm(pcm, rate, cuts):
    result, start = array('h'), 0
    fade = max(1, int(rate * .003))
    for a,b in cuts:
        lo,hi = round(a*rate),round(b*rate)
        part = array('h', pcm[start:lo])
        if start:
            for j in range(min(fade, len(part))):
                part[j] = int(part[j] * j / fade)
        for j in range(min(fade, len(part))):
            part[-1-j] = int(part[-1-j] * j / fade)
        result.extend(part)
        start = hi
    part = array('h', pcm[start:])
    if cuts:
        for j in range(min(fade, len(part))):
            part[j] = int(part[j] * j / fade)
    result.extend(part)
    return result


def envelope(pcm, rate=RATE):
    step = max(1, rate // 25)  # 25 Hz: small deterministic timeline, not a fixed talking cycle
    levels = []
    for i in range(0, len(pcm), step):
        frame = pcm[i:i+step]
        rms = math.sqrt(sum(v*v for v in frame) / max(1, len(frame))) / 32768
        levels.append(rms)
    reference = max(.02, sorted(levels)[min(len(levels)-1, int(len(levels)*.9))]) if levels else .02
    return [(round(i * step / rate, 4), round(min(1, max(0, (level - .004) / reference)), 3))
            for i,level in enumerate(levels)]


def validate_words(words, seconds):
    if not words:
        raise ValueError("Kelime zamanları boş.")
    previous = 0
    for word in words:
        s,e = word.get('s'),word.get('e')
        if (not isinstance(word.get('w'), str) or not word['w'].strip() or
            any(isinstance(x,bool) or not isinstance(x,(float,int)) or not math.isfinite(x) for x in (s,e)) or
            s < 0 or e < s or s < previous - .025 or e > seconds + .1):
            raise ValueError("Geçersiz kelime zamanı; ses/altyazı eşleşmesi durduruldu.")
        previous = e


def quality(pcm, rate, words):
    warnings = []
    peak = max((abs(x) for x in pcm), default=0)
    if peak < 200:
        warnings.append("Ses kaydı sessiz veya çok düşük seviyede.")
    if pcm and sum(abs(x) >= 32760 for x in pcm) / len(pcm) > .001:
        warnings.append("Seste taşma olabilir; seçilen okumayı dinle.")
    for a,b in zip(words,words[1:]):
        if b['s'] - a['e'] > 2.0:
            warnings.append(f"'{a['w']}' sonrası 2 saniyeden uzun ara var; nefes/tepki veya bilinçli bekleme olabilir.")
    return warnings
