#!/usr/bin/env python3
"""scenes.json -> assets/voice.m4a + index.html (HyperFrames composition).

Kullanım:  python3 build.py --render   (Windows: python build.py --render)
Sadece stdlib + ffmpeg/ffprobe + npx. Mac ve Windows'ta çalışır; "say" motoru yalnız macOS.
"""
import html
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import bgart
import layouts
import music
import sayi
import sfx
import tones
import worlds

ROOT = Path(__file__).resolve().parent
TMP = ROOT / ".build"
ASSETS = ROOT / "assets"
TAIL = 1.3  # son sahneden sonra sessiz kuyruk (sn)


def run(*cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        check=True, capture_output=True, text=True).stdout
    return float(out.strip())


# ---------- ses ----------
def _eleven_key():
    """Anahtar: ortam değişkeni ELEVENLABS_API_KEY ya da .env dosyası."""
    import os
    key = os.environ.get("ELEVENLABS_API_KEY")
    env = ROOT / ".env"
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("ELEVENLABS_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"')
    if not key:
        raise SystemExit("ELEVENLABS_API_KEY yok: .env dosyasına ELEVENLABS_API_KEY=... satırını ekle.")
    return key


def effective_voice_settings(cfg):
    """Kökte voice_settings varsa o, yoksa düşük stability'li varsayılan (duygulu okuma)."""
    return cfg.get("voice_settings") or tones.DEFAULT_VOICE_SETTINGS


def _eleven_body(cfg, text):
    return {"text": text, "model_id": cfg.get("model", "eleven_v4"), "language_code": "tr",
            "voice_settings": effective_voice_settings(cfg)}


def _eleven_post(cfg, text, endpoint):
    """ElevenLabs'e istek atar; ham yanıt baytlarını döner."""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{cfg['voice']}{endpoint}"
        "?output_format=mp3_44100_128",
        data=json.dumps(_eleven_body(cfg, text)).encode(),
        headers={"xi-api-key": _eleven_key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"ElevenLabs hatası {e.code}: {e.read()[:300].decode(errors='replace')}")


def alignment_words(al):
    """Harf zamanlarından kelime zamanı. Köşeli parantezli ses etiketleri ([excited]) kelime sayılmaz."""
    words, cur, depth = [], None, 0
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"],
                        al["character_end_times_seconds"]):
        if ch == "[":
            depth += 1
            cur = None
            continue
        if depth:
            if ch == "]":
                depth -= 1
            continue
        if ch.isspace():
            cur = None
            continue
        if cur is None:
            cur = {"w": "", "s": s, "e": e}
            words.append(cur)
        cur["w"] += ch
        cur["e"] = e
    return [w for w in words if re.search(r"\w", w["w"])]


def elevenlabs_whole(cfg, text, mp3):
    """ElevenLabs: tüm metni tek seferde seslendirir, harf zamanlarından kelime zamanı çıkarır."""
    import base64
    d = json.loads(_eleven_post(cfg, text, "/with-timestamps"))
    Path(mp3).write_bytes(base64.b64decode(d["audio_base64"]))
    return alignment_words(d["alignment"])


def spoken_scenes(cfg, eleven):
    """Sahne başına seslendirilecek metin; ElevenLabs'te sahnenin tonu varsa başına "[excited] " gibi etiket."""
    out = []
    for s in cfg["scenes"]:
        # ElevenLabs İngilizce isimleri doğru okur: ekrandaki metni seslendir; rakamlar yazıyla okunur
        if eleven:
            # satır içi etiketler ([sighs]) yalnız ElevenLabs'e gider; metin ekrandaki kelimelerle birebir
            text = sayi.spoken(" ".join(re.sub(r"[“”\"]", "", s["text"]).split()))
            t = None if text.lstrip().startswith("[") else tones.tag(s.get("tone"))
            out.append(f"[{t}] {text}" if t else text)
        else:
            out.append(sayi.spoken(tones.strip_tags(s["say"])))
    return out


PREVIEW_SCENES = 2


def build_preview(cfg):
    """İlk 2 sahnenin sesini (aynı ton/ses/model/ayar) .build/preview.mp3'e üretir; zaman damgası, loudnorm yok."""
    if cfg.get("engine") != "elevenlabs":
        raise SystemExit("Ses önizlemesi yalnız ElevenLabs motorunda var.")
    TMP.mkdir(exist_ok=True)
    text = " ".join(spoken_scenes({"scenes": cfg["scenes"][:PREVIEW_SCENES]}, True))
    mp3, stamp = TMP / "preview.mp3", TMP / "preview.key"
    key = json.dumps([text, cfg["voice"], cfg.get("model"), effective_voice_settings(cfg)])
    if not (stamp.exists() and stamp.read_text(encoding="utf-8") == key and mp3.exists()):
        mp3.write_bytes(_eleven_post(cfg, text, ""))
        stamp.write_text(key, encoding="utf-8")
    return mp3


def display_words(text):
    return re.sub(r"[“”\"]", "", tones.strip_tags(text)).split()


MAX_PAUSE = 0.65           # kelimeler arası en uzun sessizlik (sn); kökteki "max_pause" ezer
MAX_PAUSE_DRAMATIC = 1.2   # "…" "?" "!" ile biten kelimeden sonra dramatik duraklama sınırı


def plan_pause_cuts(words, max_pause):
    """Kesilecek sessizlikler [(başlangıç, bitiş)]: boşluk sınırı aşarsa sınıra indirilir.
    "…" / "..." / "?" / "!" ile biten kelimeden sonra sınır MAX_PAUSE_DRAMATIC (dramatik duraklama kalsın)."""
    cuts = []
    for a, b in zip(words, words[1:]):
        limit = max(MAX_PAUSE_DRAMATIC, max_pause) if re.search(r"(…|\.\.\.|[?!])[\"”')\]]*$", a["w"]) else max_pause
        if b["s"] - a["e"] > limit:
            cuts.append((a["e"] + limit / 2, b["s"] - limit / 2))
    return cuts


def tighten_pauses(src, words, max_pause):
    """Uzun sessizlikleri sınıra indirir (bkz. plan_pause_cuts), kelime zamanlarını kaydırır."""
    cuts = plan_pause_cuts(words, max_pause)
    if not cuts:
        return src
    keep, t = [], 0.0
    for cs, ce in cuts:
        keep.append((t, cs))
        t = ce
    keep.append((t, duration(src)))
    parts = "".join(f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS[a{i}];"
                    for i, (a, b) in enumerate(keep))
    graph = parts + "".join(f"[a{i}]" for i in range(len(keep))) + f"concat=n={len(keep)}:v=0:a=1[out]"
    out = TMP / "tight.wav"
    run("ffmpeg", "-y", "-i", src, "-filter_complex", graph, "-map", "[out]", out)

    def shift(x):
        return x - sum(ce - cs for cs, ce in cuts if ce <= x)

    for w in words:
        w["s"], w["e"] = shift(w["s"]), shift(w["e"])
    return out


def build_voice_whole(cfg):
    """Tüm metni tek seferde seslendir: tonlama cümleler arasında kopmaz.
    Sahne ve altyazı zamanları sesin kendi kelime zamanlarından gelir."""
    full, mp3, wj = TMP / "full.txt", TMP / "full.mp3", TMP / "words.json"
    eleven = cfg.get("engine") == "elevenlabs"
    spoken = spoken_scenes(cfg, eleven)
    full.write_text(" ".join(spoken), encoding="utf-8")
    if eleven:
        # aynı metin/ses/model ise önceki seslendirmeyi kullan (kredi harcama)
        stamp = TMP / "eleven.key"
        key = json.dumps([full.read_text(encoding="utf-8"), cfg["voice"], cfg.get("model"), effective_voice_settings(cfg)])
        if stamp.exists() and stamp.read_text(encoding="utf-8") == key and mp3.exists() and wj.exists():
            words = json.loads(wj.read_text(encoding="utf-8"))
        else:
            words = elevenlabs_whole(cfg, full.read_text(encoding="utf-8"), mp3)
            wj.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
            stamp.write_text(key, encoding="utf-8")
    else:
        py = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")
        run(str(py), str(ROOT / "tts_edge.py"), cfg["voice"], cfg["rate"],
            str(full), str(mp3), str(wj))
        words = json.loads(wj.read_text(encoding="utf-8"))
    mp3 = tighten_pauses(mp3, words, cfg.get("max_pause", MAX_PAUSE))
    k = 0
    for s in cfg["scenes"]:
        disp = display_words(s["text"])
        # ekrandaki her kelime seste kaç kelime ("5.6" -> "beş nokta altı" = 3)
        counts = [len(sayi.spoken(d).split()) if eleven else len(re.findall(r"\w+(?:'\w+)?", sayi.spoken(d)))
                  for d in disp]
        n = sum(counts)
        mine, k = words[k:k + n], k + n
        if len(mine) != n or 0 in counts:
            raise SystemExit(f"{s['id']}: ekran metni {n} kelime, ses {len(mine)} kelime; eşitle.")
        s["wt"], i = [], 0
        for d, c in zip(disp, counts):
            s["wt"].append((d, mine[i]["s"], mine[i + c - 1]["e"]))
            i += c
    scenes = cfg["scenes"]
    for i, s in enumerate(scenes):
        s["start"] = 0.0 if i == 0 else round(s["wt"][0][1] - 0.05, 3)
    total = round(duration(mp3) + TAIL, 3)
    for i, s in enumerate(scenes):
        end = scenes[i + 1]["start"] if i + 1 < len(scenes) else total
        s["dur"] = round(end - s["start"], 3)
        s["speech"] = round(s["wt"][-1][2] - s["start"], 3)
    master_voice(cfg, mp3, total)
    return total


def _recent_music_ids(slug):
    """Son 10 videonun müzik kimlikleri (commit'lenmiş scenes.json'dan); bu videonun kendisi hariç."""
    try:
        from app import core, procs
        m = re.match(r"\d+", slug or "")
        return core.recent_music_ids(procs.video_commits(), 10, exclude_nn=int(m.group()) if m else None)
    except Exception:
        return []


def master_voice(cfg, mp3, total):
    """Son ses (assets/voice.m4a): -14 LUFS konuşma; kökte music/sfx varsa müzik (ducking) + efektler karışır."""
    track = None
    if isinstance(cfg.get("music"), dict) and cfg["music"].get("mood"):
        track = music.ensure_track(cfg, total, ROOT / "scenes.json", _recent_music_ids(cfg.get("slug", "")), root=ROOT)
    events = [e for e in sfx.events(cfg) if (ROOT / sfx.SFX_DIR / e[0]).exists()]
    track_len = duration(track) if track else None
    offset = music.start_offset(cfg.get("slug", ""), track_len, total) if track else 0.0
    vol = cfg["music"].get("volume_db", music.MUSIC_DB) if track else music.MUSIC_DB
    graph = music.mix_graph(total, track_len, offset, vol, events, tail=TAIL)
    if graph is None:  # müzik de efekt de yok: eski tek adımlı komut
        run("ffmpeg", "-y", "-i", mp3, "-af", f"loudnorm=I=-14:TP=-1.5:LRA=11,apad=pad_dur={TAIL}",
            "-ar", "44100", "-c:a", "aac", "-b:a", "160k", ASSETS / "voice.m4a")
        return
    run(*music.mix_command(mp3, track, [ROOT / sfx.SFX_DIR / e[0] for e in events], graph, ASSETS / "voice.m4a"))


def build_voice(cfg):
    TMP.mkdir(exist_ok=True)
    ASSETS.mkdir(exist_ok=True)
    if cfg.get("engine") in ("edge", "elevenlabs"):
        return build_voice_whole(cfg)
    if sys.platform != "darwin":
        raise SystemExit("\"say\" motoru sadece macOS'ta var; scenes.json'da \"engine\": \"elevenlabs\" kullan.")
    gap = cfg["gap"]
    silence = TMP / "gap.wav"
    run("ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
        "-t", str(gap), silence)
    parts, t = [], 0.0
    for i, s in enumerate(cfg["scenes"]):
        raw, wav = TMP / f"s{i}.raw", TMP / f"s{i}.wav"
        # macOS yerleşik ses (engine "say"), çevrimdışı
        run("say", "-v", cfg["voice"], "-r", str(cfg["rate"]), "-o", str(raw) + ".aiff", sayi.spoken(tones.strip_tags(s["say"])))
        raw = Path(str(raw) + ".aiff")
        # baştaki/sondaki sessizliği kırp, sahneler arası boşluğu biz ekliyoruz
        trim = "silenceremove=start_periods=1:start_threshold=-45dB,areverse," \
               "silenceremove=start_periods=1:start_threshold=-45dB,areverse"
        run("ffmpeg", "-y", "-i", raw, "-af", trim, "-ar", "44100", "-ac", "1", wav)
        d = duration(wav)
        s["start"], s["speech"] = round(t, 3), round(d, 3)
        s["dur"] = round(d + gap, 3)
        t += d + gap
        parts += [wav, silence]
    cfg["scenes"][-1]["dur"] = round(cfg["scenes"][-1]["dur"] + TAIL, 3)
    total = round(t + TAIL, 3)
    lst = TMP / "list.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts), encoding="utf-8")
    run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst,
        "-af", f"apad=pad_dur={TAIL}", "-c:a", "aac", "-b:a", "160k",
        ASSETS / "voice.m4a")
    return total


# ---------- altyazı parçaları ----------
def chunks(text, max_words=4):
    words, out, cur = display_words(text), [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or (len(cur) > 1 and re.search(r"[.,:!?]$", w)):
            out.append(" ".join(cur))
            cur = []
    if cur:
        out.append(" ".join(cur))
    return out


def timed_chunks(scene):
    hi = layouts.layout_of(scene) == "yakin"  # kart yok, Kömür büyük: altyazı yukarıda
    end = round(scene["start"] + scene["dur"], 3)
    if "wt" in scene:  # gerçek kelime zamanları
        groups, cur = [], []
        for item in scene["wt"]:
            cur.append(item)
            if len(cur) >= 4 or (len(cur) > 1 and re.search(r"[.,:!?]$", item[0])):
                groups.append(cur)
                cur = []
        if cur:
            groups.append(cur)
        res = []
        for gi, g in enumerate(groups):
            st = max(scene["start"], g[0][1] - 0.05) if gi else scene["start"]
            nxt = groups[gi + 1][0][1] - 0.05 if gi + 1 < len(groups) else end
            res.append((" ".join(w for w, _, _ in g), round(st, 3), round(nxt - st, 3), hi))
        return res
    parts = chunks(scene["text"])
    weights = [len(p) + 4 for p in parts]
    total_w, t, res = sum(weights), scene["start"], []
    for p, w in zip(parts, weights):
        d = scene["speech"] * w / total_w
        res.append((p, round(t, 3), round(d, 3), hi))
        t += d
    # son parça sahne sonuna kadar ekranda kalsın
    p, s, _, hi = res[-1]
    res[-1] = (p, s, round(scene["start"] + scene["dur"] - s, 3), hi)
    return res


# ---------- görseller ----------
VISUALS = {
    "none": "",
    "meter": """
      <div class="card meter">
        <div class="meter-label"><span>KOTA</span><span class="meter-pct">%<b>100</b></span></div>
        <div class="meter-track"><div class="meter-fill"></div></div>
        <div class="meter-days"><span>Pzt</span><span>Sal</span><span class="dead">Çar ✕</span></div>
      </div>""",
    "models": """
      <div class="card models">
        <div class="row"><b class="m haiku">HAIKU</b><span>arama · okuma · özet</span></div>
        <div class="row"><b class="m sonnet">SONNET</b><span>kod · hata · test</span></div>
        <div class="row"><b class="m opus">OPUS</b><span>sadece zor iş</span></div>
      </div>""",
    "agents": """
      <div class="card agents">
        <div class="agent on">ajan 1</div><div class="agent on">ajan 2</div>
        <div class="agent off">ajan 3</div><div class="agent off">ajan 4</div>
      </div>""",
    "chat": """
      <div class="card chat">
        <div class="bubble">bu konuşma uzadı</div>
        <div class="arrow">↓</div>
        <div class="doc"><b>handoff.md</b><i></i><i></i><i class="s"></i></div>
      </div>""",
    "skills": """
      <div class="card skills">
        <div class="sk"><b>brainstorming</b><span>1 satır</span></div>
        <div class="sk"><b>debugging</b><span>1 satır</span></div>
        <div class="sk"><b>handoff</b><span>1 satır</span></div>
        <div class="sk-note">gerisi lazım olunca yüklenir</div>
      </div>""",
    "lie": """
      <div class="card lie">
        <div class="bubble">Bu sözü kim söyledi?</div>
        <div class="ai">Kesinlikle Einstein. %100 eminim.</div>
        <div class="stamp-wrap"><div class="stamp" data-layout-allow-occlusion>UYDURMA</div></div>
      </div>""",
}


def visual_html(s):
    if s["visual"] == "ask":  # kullanıcı balonu + altında kısa not (scenes.json: "ask", "note")
        # ✓/✕ Inter'de yok: yedek fontla çizilince render işçileri arasında kart boyu değişip titriyor.
        # İşareti at, ✕ notu kırmızı yap.
        note = s["note"].strip()
        bad = note.endswith("✕")
        note = note.rstrip("✓✕ ").strip()
        return f"""
      <div class="card ask">
        <div class="bubble">{html.escape(s['ask'])}</div>
        <div class="note{' bad' if bad else ''}">{html.escape(note)}</div>
      </div>"""
    if s["visual"] == "list":  # başlık + sırayla gelen maddeler (scenes.json: "title", "items")
        items = "".join(f'<div class="li"><span>{i + 1}</span>{html.escape(x)}</div>' for i, x in enumerate(s["items"]))
        return f"""
      <div class="card list">
        <div class="list-title">{html.escape(s['title'])}</div>{items}
      </div>"""
    if s["visual"] == "made":  # istek balonu -> ortaya çıkan dosya (scenes.json: "ask", "file")
        return f"""
      <div class="card chat">
        <div class="bubble">{html.escape(s['ask'])}</div>
        <div class="arrow">↓</div>
        <div class="doc"><b>{html.escape(s['file'].rstrip('✓✕ ').strip())}</b><i></i><i></i><i class="s"></i></div>
      </div>"""
    if s["visual"] == "vs":  # önce/sonra ya da mit/gerçek (scenes.json: "a", "b" = {"label", "text"})
        def side(k):
            return (f'<div class="vs-{k}"><b>{html.escape(s[k]["label"])}</b>'
                    f'<p>{html.escape(s[k]["text"])}</p></div>')
        return f"""
      <div class="card vs">
        {side("a")}
        <div class="vs-line"></div>
        {side("b")}
      </div>"""
    return VISUALS[s["visual"]]

KOMUR_SVG = """
<svg id="komur" viewBox="0 0 400 430" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <radialGradient id="iris" cx="50%" cy="38%" r="60%">
      <stop offset="0" stop-color="#f4f56a"/><stop offset="1" stop-color="#9aa51c"/>
    </radialGradient>
  </defs>
  <ellipse cx="200" cy="440" rx="175" ry="140" fill="#12141b"/>
  <path d="M120 330 Q200 300 280 330 L265 430 L135 430 Z" fill="#fffaf0"/>
  <g id="ears">
    <polygon points="78,190 62,28 182,118" fill="#171a23"/>
    <polygon points="98,165 88,72 160,122" fill="#2b303c"/>
    <polygon points="322,190 338,28 218,118" fill="#171a23"/>
    <polygon points="302,165 312,72 240,122" fill="#2b303c"/>
  </g>
  <ellipse cx="200" cy="215" rx="158" ry="135" fill="#171a23"/>
  <g transform="translate(200 120)">
    <polygon points="0,-30 9,-9 31,-9 13,5 20,27 0,14 -20,27 -13,5 -31,-9 -9,-9"
             fill="#ffd43b" stroke="#fff6d0" stroke-width="4" stroke-linejoin="round"/>
    <circle cx="-6" cy="-2" r="2.6" fill="#3b2f00"/><circle cx="6" cy="-2" r="2.6" fill="#3b2f00"/>
    <path d="M-6 5 Q0 10 6 5" stroke="#3b2f00" stroke-width="2.4" fill="none" stroke-linecap="round"/>
  </g>
  <g id="eyes">
    <circle cx="140" cy="215" r="50" fill="#0b0c10"/>
    <circle cx="260" cy="215" r="50" fill="#0b0c10"/>
    <circle cx="140" cy="215" r="43" fill="url(#iris)"/>
    <circle cx="260" cy="215" r="43" fill="url(#iris)"/>
    <g id="pupils">
      <ellipse cx="140" cy="218" rx="25" ry="31" fill="#0b0c10"/>
      <ellipse cx="260" cy="218" rx="25" ry="31" fill="#0b0c10"/>
      <circle cx="128" cy="202" r="10" fill="#fff"/><circle cx="248" cy="202" r="10" fill="#fff"/>
      <circle cx="150" cy="232" r="4.5" fill="#fff"/><circle cx="270" cy="232" r="4.5" fill="#fff"/>
    </g>
    <ellipse class="lid" cx="140" cy="215" rx="52" ry="52" fill="#171a23"/>
    <ellipse class="lid" cx="260" cy="215" rx="52" ry="52" fill="#171a23"/>
  </g>
  <path d="M188 272 L212 272 L200 286 Z" fill="#3a3f4c"/>
  <path d="M180 298 Q190 308 200 296 Q210 308 220 298" stroke="#4a5060" stroke-width="5"
        fill="none" stroke-linecap="round"/>
  <ellipse id="mouth" cx="200" cy="312" rx="13" ry="11" fill="#5a1d2a"/>
  <g stroke="#f2f2f2" stroke-width="4.5" stroke-linecap="round">
    <line x1="150" y1="282" x2="40" y2="262"/><line x1="150" y1="294" x2="34" y2="300"/>
    <line x1="152" y1="306" x2="48" y2="338"/>
    <line x1="250" y1="282" x2="360" y2="262"/><line x1="250" y1="294" x2="366" y2="300"/>
    <line x1="248" y1="306" x2="352" y2="338"/>
  </g>
</svg>"""


def head_span(cls, text, cap, hl=False):
    """Sığmayan başlık satırını zoom ile küçült: iki satıra taşarsa altındaki kartın arkasında kalır.
    hl: satırın altına süpürülen vurgu şeridi (fx "vurgu")."""
    fit = f' style="zoom:{cap / len(text):.3f}"' if len(text) > cap else ""
    inner = html.escape(text)
    if hl:
        inner = f'<em class="hlw">{inner}<i class="hl"></i></em>'
    return f'<span class="{cls}"{fit}>{inner}</span>'


DEV_ZOOM = 2.0  # dev düzen: başlık satırı normal başlığın en çok bu kadar katı olur
DEV_MAX_H = 960  # dev başlık kutusunun (altyazıdan önceki alan) kullanılabilir yüksekliği, px


def _rules(world):
    return re.findall(r"([^{}]+)\{([^}]*)\}", world.css)


def rule_insets(world, sel, default):
    """Dünya CSS'inde `sel` kuralının left/right px değerleri; yoksa default. Düzenler dünyanın kendi
    kart/başlık kenar boşluğunu korusun diye (gece 90/90, diğerleri 60/160, bazıları özel)."""
    left, right = default
    for s_, body in _rules(world):
        if sel in [x.strip() for x in s_.split(",")]:
            m = re.search(r"(?<![-\w])left\s*:\s*(\d+)px", body)
            left = int(m.group(1)) if m else left
            m = re.search(r"(?<![-\w])right\s*:\s*(\d+)px", body)
            right = int(m.group(1)) if m else right
    return left, right


def head_px(world, sel, default):
    """Dünyanın başlık satırı (.l1/.l2) yazı boyu (px)."""
    px = default
    for s_, body in _rules(world):
        if sel in [x.strip() for x in s_.split(",")]:
            m = re.search(r"font(?:-size)?\s*:\s*(?:[^;}]*?\s)?(\d+)px", body)
            px = int(m.group(1)) if m else px
    return px


def dev_zooms(head, world):
    """dev düzen: her satırın zoom'u. En uzun kelime genişliğe sığar, toplam yükseklik DEV_MAX_H'yi aşmaz."""
    caps = world.head_chars
    sizes = (head_px(world, ".l1", 104), head_px(world, ".l2", 120))
    lines = [h.split() or [h] for h in head[:2]]
    zs = [min(DEV_ZOOM, 0.95 * cap / max(len(w) for w in ws)) for ws, cap in zip(lines, caps)]

    def height(zs):
        total = 0.0
        for ws, cap, size, z in zip(lines, caps, sizes, zs):
            budget, n, cur = 0.95 * cap / z, 1, len(ws[0])
            for w in ws[1:]:
                if cur + 1 + len(w) <= budget:
                    cur += 1 + len(w)
                else:
                    n, cur = n + 1, len(w)
            total += n * size * z * 1.3
        return total

    while height(zs) > DEV_MAX_H and max(zs) > 1.0:
        zs = [max(1.0, z * 0.95) for z in zs]
    return zs


def dev_span(cls, text, z, hl=False):
    """dev düzen: kelimeler ayrı öğe (tek tek vurularak gelir), satır z kat büyür."""
    words = text.split() or [text]
    inner = " ".join(f'<i class="dw">{html.escape(w)}</i>' for w in words)
    if hl:
        inner += '<i class="hl"></i>'
    return f'<span class="{cls}" style="zoom:{z:.3f}">{inner}</span>'


def particles_html(sid):
    pts = "".join(
        f'<i class="pt" data-layout-allow-occlusion style="width:{p["size"]}px;height:{p["size"]}px;'
        f'margin:{-p["size"] // 2}px 0 0 {-p["size"] // 2}px;background:{p["color"]};'
        f'border-radius:{"50%" if p["round"] else "22%"}"></i>' for p in layouts.particles(sid))
    return f'<div class="pxs" data-layout-allow-occlusion>{pts}</div>'


def scene_html(s, world):
    lay, fx = layouts.layout_of(s), layouts.fx_of(s)
    hl = "vurgu" in fx
    if lay == "dev":
        zs = dev_zooms(s["head"], world)
        h1, h2 = (dev_span(c, x, z, hl and c == "l2") for c, x, z in zip(("l1", "l2"), s["head"], zs))
    else:
        h1, h2 = (head_span(c, x, cap, hl and c == "l2")
                  for c, x, cap in zip(("l1", "l2"), s["head"], world.head_chars))
    hdef = (60, 60) if world.id == "gece" else (60, 160)
    cdef = (90, 90) if world.id == "gece" else (60, 160)
    hl_, hr_ = rule_insets(world, ".head", hdef)
    # dev/ust: öğeler akış içinde dizilir; dünyanın kendi kenar boşlukları satır içi margin olarak korunur
    flow = f' style="margin:0 {hr_}px 0 {hl_}px"' if lay in ("dev", "ust") else ""
    head = f'<h1 class="head"{flow} data-layout-allow-overlap>{h1}{h2}</h1>'
    visual = visual_html(s) if layouts.has_card(s) else ""
    cls = f" lay-{lay}" if s.get("layout") == lay and lay in ("yan", "dev", "ust") else ""
    if lay == "yan":  # kart Kömür'ün karşı yanına kayar, kuyruğu Kömür'e doğru
        if layouts.komur_pos(s) in ("sag", "kose"):
            cls += " lay-yan-r"
        body, _, close = visual.rpartition("</div>")
        visual = f'{body}<i class="tail"></i></div>{close}'
    if lay == "ust":
        cl, cr = rule_insets(world, ".card", cdef)
        visual = re.sub(r'(<div class="card[^"]*")', rf'\1 style="margin:0 {cr}px 0 {cl}px"', visual, count=1)
    body = f'<div class="col">{visual}{head}</div>' if lay in ("ust", "dev") else f"{head}\n      {visual}"
    burst = particles_html(s["id"]) if "parcacik" in fx else ""
    burst = (bgart.art_html(s) if "_bgart" in s else "") + burst  # arka plan ikonları en arkada
    return f"""
    <section id="sc-{s['id']}" class="clip scene{cls}" data-start="{s['start']}" data-duration="{s['dur']}">
      {burst}{body}
    </section>"""


def fx_js(s, sid, t, shake_at):
    """Sahne efektleri: kamera (#cam), parçacık, sarsıntı, vurgu şeridi."""
    sp, fx, js = s["speech"], layouts.fx_of(s), []
    if "itis" in fx or "kayma" in fx:
        x0, x1 = (40, -40) if "kayma" in fx else (0, 0)
        sc1 = 1.08 if "itis" in fx else 1
        js.append(f'tl.fromTo("#cam", {{scale: 1, x: {x0}}}, {{scale: {sc1}, x: {x1}, duration: {s["dur"]}, '
                  f'ease: "none", immediateRender: false}}, {t});')
        js.append(f'tl.set("#cam", {{scale: 1, x: 0}}, {t + s["dur"]:.2f});')  # sahne sonunda sıfırla
    if "parcacik" in fx:
        b = t + 0.05
        js.append(f'tl.set("{sid} .pt", {{opacity: 1}}, {b:.2f});')
        for k, p in enumerate(layouts.particles(s["id"])):
            js.append(f'tl.fromTo("{sid} .pt:nth-child({k + 1})", {{x: 0, y: 0, scale: 0.4}}, '
                      f'{{x: {p["dx"]}, y: {p["dy"]}, scale: 1, duration: 0.9, ease: "power3.out", immediateRender: false}}, '
                      f'{b + p["delay"]:.2f});')
        js.append(f'tl.to("{sid} .pt", {{opacity: 0, duration: 0.5, ease: "power1.in"}}, {b + 0.45:.2f});')
    if "sarsinti" in fx:
        target = f"{sid} .card" if layouts.has_card(s) else f"{sid} .head"
        steps = ", ".join(f"{{x: {x}, duration: 0.06}}" for x in (-18, 16, -11, 7, 0))
        js.append(f'tl.to("{target}", {{keyframes: [{steps}]}}, {shake_at:.2f});')
    if "vurgu" in fx:
        js.append(f'tl.from("{sid} .hl", {{scaleX: 0, transformOrigin: "left center", duration: 0.45, '
                  f'ease: "power3.out"}}, {t + 0.6:.2f});')
    return js


def scene_js(s, world, last=False):
    t, sid = s["start"], f"#sc-{s['id']}"
    mo = world.motion
    if layouts.layout_of(s) == "dev":  # kelime kelime vurularak gelir
        n = sum(len(x.split()) or 1 for x in s["head"])
        stag = round(min(0.18, max(s["speech"] * 0.45, 0.5) / n), 2)
        js = [f'tl.from("{sid} .dw", {{scale: 1.9, opacity: 0, duration: 0.3, ease: "power4.out", stagger: {stag}}}, {t});']
    else:
        js = [
            f'tl.from("{sid} .l1", {mo["l1"]}, {t});',
            f'tl.from("{sid} .l2", {mo["l2"]}, {t + 0.12});',
        ]
    v, sp = (s["visual"] if layouts.has_card(s) else "none"), s["speech"]
    shake_at = layouts.shake_time(s)  # kartsız sahnede başlık; kartlıda kart yerleşince / damga vurulunca
    if v != "none":
        # kart, ilk içeriğiyle birlikte gelsin; boş kart ekranda beklemesin
        js.append(f'tl.from("{sid} .card", {mo["card"]}, {layouts.card_time(s):.2f});')
    if v == "vs":  # b sonradan gelir, aradaki çizgi süpürülür
        js += [f'tl.from("{sid} .vs-line", {{scaleX: 0, transformOrigin: "left center", duration: 0.4, '
               f'ease: "power3.out"}}, {t + sp * 0.45:.2f});',
               f'tl.from("{sid} .vs-b", {{y: 50, opacity: 0, duration: 0.4, ease: "power3.out"}}, {layouts.vs_b_time(s):.2f});']
    if v == "meter":
        js += [f'tl.fromTo("{sid} .meter-fill", {{width: "100%"}}, {{width: "2%", duration: {sp * 0.8:.2f}, ease: "power2.in"}}, {t + 0.5});',
               f'tl.to("{sid} .meter-fill", {{backgroundColor: "#ff4d4d", duration: 0.3}}, {t + sp * 0.6:.2f});',
               f'tl.fromTo("{sid} .meter-pct b", {{innerText: 100}}, {{innerText: 0, snap: {{innerText: 1}}, '
               f'duration: {sp * 0.8:.2f}, ease: "power2.in"}}, {t + 0.5});',
               f'tl.from("{sid} .dead", {{scale: 2, opacity: 0, duration: 0.3, ease: "back.out(3)"}}, {t + sp * 0.8:.2f});']
    if v == "models":
        for i in range(3):
            js.append(f'tl.from("{sid} .row:nth-child({i + 1})", {{x: -160, opacity: 0, duration: 0.35, ease: "back.out(1.6)"}}, '
                      f'{t + sp * (0.42 + 0.17 * i):.2f});')
    if v == "agents":
        js += [f'tl.from("{sid} .agent", {{scale: 0, duration: 0.3, stagger: 0.1, ease: "back.out(2)"}}, {t + 0.35});',
               f'tl.to("{sid} .agent.off", {{opacity: 0.25, filter: "grayscale(1)", duration: 0.3}}, {t + sp * 0.6:.2f});']
    if v == "chat":
        js += [f'tl.from("{sid} .bubble", {{scale: 0, transformOrigin: "right bottom", duration: 0.35, ease: "back.out(2)"}}, {t + sp * 0.45:.2f});',
               f'tl.from("{sid} .arrow", {{y: -40, opacity: 0, duration: 0.3}}, {t + sp * 0.68:.2f});',
               f'tl.from("{sid} .doc", {{y: 60, opacity: 0, rotate: -6, duration: 0.4, ease: "back.out(2)"}}, {t + sp * 0.75:.2f});']
    if v == "skills":
        js += [f'tl.from("{sid} .sk", {{x: 140, opacity: 0, duration: 0.3, stagger: 0.12}}, {t + sp * 0.35:.2f});',
               f'tl.from("{sid} .sk-note", {{opacity: 0, y: 20, duration: 0.35}}, {t + sp * 0.75:.2f});']
    if v == "lie":
        js += [f'tl.from("{sid} .bubble", {{scale: 0, transformOrigin: "right bottom", duration: 0.35, ease: "back.out(2)"}}, {t + 0.45:.2f});',
               f'tl.from("{sid} .ai", {{scale: 0, transformOrigin: "left bottom", duration: 0.35, ease: "back.out(2)"}}, {t + sp * 0.35:.2f});',
               f'tl.from("{sid} .stamp", {{scale: 2.6, opacity: 0, duration: 0.3, ease: "power4.in"}}, {t + sp * 0.72:.2f});']
    if v == "made":
        js += [f'tl.from("{sid} .bubble", {{scale: 0, transformOrigin: "right bottom", duration: 0.35, ease: "back.out(2)"}}, {t + 0.4:.2f});',
               f'tl.from("{sid} .arrow", {{y: -40, opacity: 0, duration: 0.3}}, {t + min(sp * 0.4, 1.0):.2f});',
               f'tl.from("{sid} .doc", {{y: 60, opacity: 0, rotate: -6, duration: 0.4, ease: "back.out(2)"}}, {t + min(sp * 0.5, 1.4):.2f});']
    if v == "ask":
        js += [f'tl.from("{sid} .bubble", {{scale: 0, transformOrigin: "right bottom", duration: 0.35, ease: "back.out(2)"}}, {t + min(sp * 0.3, 1.2):.2f});',
               f'tl.from("{sid} .note", {{opacity: 0, y: 30, duration: 0.35, ease: "power3.out"}}, {t + sp * 0.62:.2f});']
    if v == "list":
        n = len(s["items"])
        times = [t + 0.6 + (sp - 1.2) * i / n for i in range(n)]
        # "cues": her madde, seste o kelime söylendiği an gelsin
        words = [(re.sub(r"\W", "", w).casefold(), st) for w, st, _ in s.get("wt", [])]
        k = 0
        for i, cue in enumerate(s.get("cues", [])):
            c = cue.casefold()
            hit = next((j for j in range(k, len(words)) if words[j][0].startswith(c)), None)
            if hit is not None:
                times[i], k = max(words[hit][1] - 0.15, t + 0.3), hit + 1
        for i in range(n):
            js.append(f'tl.from("{sid} .li:nth-of-type({i + 2})", {{x: -140, opacity: 0, duration: 0.35, ease: "back.out(1.6)"}}, '
                      f'{times[i]:.2f});')
    js += fx_js(s, sid, t, shake_at)
    if "_bgart" in s:
        js += bgart.art_js(s)
    if not last:  # çıkış: bitişten 0,25 sn önce yukarı kayıp solar (son sahne kapanış karesi olarak kalır)
        out = t + s["dur"] - 0.25
        for sel in (".head", ".card") if layouts.has_card(s) else (".head",):
            js.append(f'tl.to("{sid} {sel}", {{opacity: 0, y: -40, duration: 0.25, ease: "power2.in"}}, {out:.2f});')
    return "\n      ".join(js)


def komur_js(cfg, total, subs):
    js = []
    # nefes / hafif sallanma
    reps = math.ceil(total / 0.7)
    js.append(f'tl.to("#komur", {{y: -12, duration: 0.7, yoyo: true, repeat: {reps}, ease: "sine.inOut"}}, 0);')
    # göz kırpma
    js.append('tl.set("#komur .lid", {scaleY: 0, transformOrigin: "50% 0%"}, 0);')
    t = 1.3
    while t < total - 0.3:
        js.append(f'tl.to("#komur .lid", {{scaleY: 1, duration: 0.07, yoyo: true, repeat: 1}}, {t:.2f});')
        t += 2.9
    # konuşurken ağız
    js.append('tl.set("#mouth", {scaleY: 0.15, transformOrigin: "50% 0%"}, 0);')
    for s in cfg["scenes"]:
        k, end = s["start"], s["start"] + s["speech"]
        while k < end - 0.1:
            js.append(f'tl.to("#mouth", {{scaleY: 1, duration: 0.07}}, {k:.2f});')
            js.append(f'tl.to("#mouth", {{scaleY: 0.15, duration: 0.07}}, {k + 0.12:.2f});')
            k += 0.26
    # sahne geçişlerinde bakış ve kulak oynatma
    moving = layouts.komur_active(cfg["scenes"])
    state = (540, 1.0, 1)
    for i, s in enumerate(cfg["scenes"]):
        dx = (-8, 8)[i % 2]
        js.append(f'tl.to("#pupils", {{x: {dx}, duration: 0.25}}, {s["start"]:.2f});')
        if moving:  # sahne düzeni/konumu istenmiş: Kömür yeni yere kayar (gizli: kenardan çıkar, sonra girer)
            state = layouts.komur_state(s, state)
            cx, sc, flip = state
            props = f'x: {cx - layouts.KOMUR_W / 2:g}, scaleX: {flip * sc:g}, scaleY: {sc:g}, transformOrigin: "50% 100%"'
            if i == 0:
                js.append(f'tl.set("#komur", {{{props}}}, {s["start"]:.2f});')
            else:
                js.append(f'tl.to("#komur", {{{props}, duration: 0.5, ease: "power3.inOut"}}, {s["start"]:.2f});')
        else:
            # görseli olmayan sahnede Kömür büyüyüp öne çıkar
            scale = 1.55 if s["visual"] == "none" else 1
            js.append(f'tl.to("#komur", {{scale: {scale}, transformOrigin: "50% 100%", duration: 0.45, '
                      f'ease: "back.out(1.6)"}}, {s["start"]:.2f});')
        js.append(f'tl.to("#ears", {{rotate: {dx / 4}, transformOrigin: "50% 100%", duration: 0.12, yoyo: true, repeat: 1}}, {s["start"]:.2f});')
    # altyazı vurgusu
    for i, (_, st, _, _) in enumerate(subs):
        js.append(f'tl.from("#sub-{i}", {{scale: 0.82, opacity: 0, duration: 0.12, ease: "back.out(2)"}}, {st});')
    return "\n      ".join(js)


def komur_svg(world):
    if not world.accessory:
        return KOMUR_SVG
    return KOMUR_SVG.replace("</svg>", f'<g id="acc">{world.accessory}</g></svg>')


# Düzen kuralları dünya CSS'inden sonra gelir ve daha özeldir (#root .scene.lay-*): dünyanın
# renk ve yazı tipini korur, yalnız yerleşimi ezer.
ENGINE_CSS = """#cam { position: absolute; inset: 0; }
      .pxs { position: absolute; left: 540px; top: 820px; width: 0; height: 0; z-index: 5; pointer-events: none; }
      .pt { position: absolute; left: 0; top: 0; opacity: 0; }
      .dw { display: inline-block; }
      .hlw { position: relative; display: inline-block; font-style: inherit; }
      .hl { position: absolute; left: 0; right: 0; bottom: -6px; height: 14px; border-radius: 7px; background: var(--accent); }
      #root .scene.lay-dev .col { position: absolute; left: 0; right: 0; top: 150px; height: 1000px; display: flex;
        flex-direction: column; justify-content: center; }
      #root .scene.lay-dev .col > .head { position: relative; top: 0; left: 0; right: 0; width: auto; line-height: 1.25; }
      #root .scene.lay-dev .head span { padding: 6px 0; }
      #root .scene.lay-dev .l2 { position: relative; }
      #root .scene.lay-yan .card { left: 190px; right: 140px; padding: 40px 36px; }
      #root .scene.lay-yan-r .card { left: 140px; right: 190px; }
      #root .scene.lay-yan .tail { position: absolute; left: 40px; bottom: -40px; width: 0; height: 0;
        border-right: 46px solid transparent; border-top: 42px solid var(--card); }
      #root .scene.lay-yan-r .tail { left: auto; right: 40px; border-right: 0; border-left: 46px solid transparent; }
      #root .scene.lay-ust .col { position: absolute; inset: 0; display: flex; flex-direction: column;
        padding: 200px 0 0; gap: 70px; }
      #root .scene.lay-ust .col > .card, #root .scene.lay-ust .col > .head { position: relative; top: 0; left: 0;
        right: 0; width: auto; }"""

# Kömür tek öğe: dünyanın kendi konumunu bırakıp x ile yerleştirilir (GSAP x/scaleX/scaleY)
KOMUR_CSS = f"#root #komur {{ left: 0; right: auto; margin-left: 0; width: {layouts.KOMUR_W}px; bottom: -30px; }}"

VS_CSS = """.vs { display: flex; flex-direction: column; gap: 22px; }
      .vs b { display: inline-block; font: 400 46px var(--font-display); padding: 6px 22px; border-radius: 14px;
        background: var(--accent); color: var(--accent-ink, #151821); border-left: 16px solid; }
      .vs-a b { border-left-color: var(--pill-3, #b2442e); } .vs-b b { border-left-color: var(--pill-1, #2f8f6b); }
      .vs p { margin-top: 12px; font: 700 48px/1.2 var(--font-body); }
      .vs-line { height: 8px; border-radius: 4px; background: var(--line, #cfc6b2); }"""


def build_html(cfg, total):
    world = worlds.get(cfg.get("world"))
    subs = [c for s in cfg["scenes"] for c in timed_chunks(s)]
    sub_html = "\n".join(
        f'    <div id="sub-{i}" class="clip sub{" high" if hi else ""}" data-start="{st}" data-duration="{d}">'
        f'<span>{html.escape(p)}</span></div>'
        for i, (p, st, d, hi) in enumerate(subs))
    sc = cfg["scenes"]
    scenes = "".join(scene_html(s, world) for s in sc)
    scene_anims = "\n      ".join(scene_js(s, world, last=i == len(sc) - 1) for i, s in enumerate(sc))
    if any({"itis", "kayma"} & set(layouts.fx_of(s)) for s in sc):  # kamera sarmalayıcısı (Kömür ve altyazı dışında)
        scenes = f'<div id="cam">{scenes}\n    </div>'
        scene_anims = 'tl.set("#cam", {transformOrigin: "50% 45%"}, 0);\n      ' + scene_anims
    css = []
    if layouts.engine_active(sc):
        css.append(ENGINE_CSS)
    if layouts.komur_active(sc):
        css.append(KOMUR_CSS)
    if any(s["visual"] == "vs" for s in sc):
        css.append(VS_CSS)
    if any("_bgart" in s for s in sc):
        css.append(bgart.ART_CSS)
    engine_css = "".join("\n      " + c for c in css)
    fx_js = worlds.transition_js(world.transition, [(s["start"], f"#sc-{s['id']}") for s in cfg["scenes"]])
    if fx_js:
        fx_js = "\n      " + fx_js
    page = TEMPLATE.format(
        title=html.escape(cfg["title"]), total=total, scenes=scenes, subs=sub_html,
        komur=komur_svg(world), world_css=worlds.world_css(world) + engine_css, decor=world.decor,
        fx='\n      <div id="fx"></div>' if world.transition != "none" else "",
        scene_anims=scene_anims + fx_js, komur_anims=komur_js(cfg, total, subs))
    (ROOT / "index.html").write_text(page, encoding="utf-8")
    (TMP / "timings.json").write_text(json.dumps(cfg["scenes"], ensure_ascii=False, indent=1), encoding="utf-8")


TEMPLATE = """<!doctype html>
<html lang="tr" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <title>{title}</title>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      /* Fontlar projede: render internete bağlı kalmasın (Türkçe harfler latin-ext'te) */
      @font-face {{ font-family: "Anton"; font-weight: 400; font-display: block;
        src: url("assets/fonts/anton-latin.woff2") format("woff2");
        unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD; }}
      @font-face {{ font-family: "Anton"; font-weight: 400; font-display: block;
        src: url("assets/fonts/anton-latin-ext.woff2") format("woff2");
        unicode-range: U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF; }}
      @font-face {{ font-family: "Inter"; font-weight: 400 900; font-display: block;
        src: url("assets/fonts/inter-latin.woff2") format("woff2");
        unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD; }}
      @font-face {{ font-family: "Inter"; font-weight: 400 900; font-display: block;
        src: url("assets/fonts/inter-latin-ext.woff2") format("woff2");
        unicode-range: U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF; }}
      :root {{
        --ground: #0d1322; --ground-2: #1b2a4a; --ink: #ffffff; --accent: #ffd43b;
        --muted: #9fb0d0; --card: #f4efe3; --card-ink: #151821; --good: #3ddc84; --bad: #ff4d4d;
        --font-display: "Anton", sans-serif; --font-body: "Inter", system-ui, sans-serif;
      }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: 1080px; height: 1920px; overflow: hidden;
        background: radial-gradient(ellipse 90% 60% at 50% 78%, var(--ground-2), var(--ground) 70%); }}
      #root {{ position: relative; width: 100%; height: 100%; font-family: var(--font-body); color: var(--ink); }}
      .dots {{ position: absolute; inset: 0; background-image: radial-gradient(#ffffff14 2px, transparent 2px);
        background-size: 54px 54px; }}
      .scene {{ position: absolute; inset: 0; }}
      .head {{ position: absolute; top: 170px; left: 60px; right: 60px; text-align: center;
        font-family: var(--font-display); font-weight: 400; line-height: 1.1; text-transform: uppercase; }}
      .head span {{ display: block; text-shadow: 0 8px 0 #00000066; }}
      .l1 {{ font-size: 104px; color: var(--ink); }}
      .l2 {{ font-size: 120px; color: var(--accent); }}
      .card {{ position: absolute; top: 590px; left: 90px; right: 90px; background: var(--card); color: var(--card-ink);
        border-radius: 34px; padding: 44px 48px; box-shadow: 0 24px 0 #00000055; }}
      .meter-label {{ display: flex; justify-content: space-between; font: 800 52px var(--font-body); }}
      .meter-track {{ margin-top: 26px; height: 64px; border-radius: 32px; background: #d9d2c2; overflow: hidden; }}
      .meter-fill {{ height: 100%; width: 100%; background: var(--good); border-radius: 32px; }}
      .meter-days {{ margin-top: 26px; display: flex; justify-content: space-between; font: 600 40px var(--font-body); color: #555; }}
      .meter-days .dead {{ color: var(--bad); font-weight: 800; }}
      .models .row {{ display: flex; align-items: center; gap: 30px; padding: 18px 0; font: 600 44px var(--font-body); }}
      .models .row + .row {{ border-top: 3px dashed #cfc6b2; }}
      .m {{ font: 400 54px var(--font-display); color: #fff; padding: 8px 24px; border-radius: 16px; min-width: 250px; text-align: center; }}
      .haiku {{ background: #2f8f6b; }} .sonnet {{ background: #3a6fd8; }} .opus {{ background: #b2442e; }}
      .agents {{ display: grid; grid-template-columns: 1fr 1fr; gap: 28px; }}
      .agent {{ font: 800 50px var(--font-body); text-align: center; padding: 46px 0; border-radius: 26px; color: #fff; }}
      .agent.on {{ background: var(--good); color: #0d3320; }} .agent.off {{ background: #5b6478; }}
      .chat {{ display: flex; flex-direction: column; align-items: center; gap: 14px; }}
      .bubble {{ align-self: flex-end; background: #3a6fd8; color: #fff; font: 800 52px var(--font-body);
        padding: 26px 40px; border-radius: 40px 40px 8px 40px; }}
      .arrow {{ font: 800 70px var(--font-body); color: var(--card-ink); }}
      .doc {{ width: 460px; background: #fff; border: 4px solid var(--card-ink); border-radius: 20px; padding: 26px 30px; }}
      .doc b {{ display: block; font: 800 42px var(--font-body); margin-bottom: 16px; }}
      .doc i {{ display: block; height: 16px; border-radius: 8px; background: #d9d2c2; margin-top: 14px; }}
      .doc i.s {{ width: 60%; }}
      .sk {{ display: flex; justify-content: space-between; font: 600 46px var(--font-body); padding: 14px 0; }}
      .sk span {{ background: var(--accent); padding: 2px 18px; border-radius: 12px; font-weight: 800; }}
      .sk-note {{ margin-top: 18px; font: 800 44px var(--font-body); color: #2f8f6b; text-align: center; }}
      .lie, .ask {{ display: flex; flex-direction: column; gap: 28px; }}
      .ai {{ align-self: flex-start; background: #fff; color: var(--card-ink); border: 4px solid var(--card-ink);
        font: 800 48px var(--font-body); padding: 24px 36px; border-radius: 40px 40px 40px 8px; }}
      .stamp-wrap {{ position: absolute; right: 30px; bottom: -56px; transform: rotate(-10deg); }}
      .stamp {{ font: 400 96px var(--font-display); color: var(--bad); background: var(--card); border: 9px solid var(--bad);
        padding: 0 28px; border-radius: 18px; letter-spacing: 4px; }}
      .list {{ display: flex; flex-direction: column; gap: 22px; }}
      .list-title {{ font: 800 38px var(--font-body); color: #6b6f7a; text-transform: uppercase; letter-spacing: 3px; }}
      .li {{ display: flex; align-items: center; gap: 26px; font: 700 50px var(--font-body); line-height: 1.15; }}
      .li span {{ flex: none; width: 70px; height: 70px; border-radius: 35px; background: var(--accent); color: var(--card-ink);
        font: 400 46px var(--font-display); display: flex; align-items: center; justify-content: center; }}
      .note {{ align-self: center; font: 800 46px/56px var(--font-body); color: #2f8f6b; }}
      .note.bad {{ color: #b8322a; }}
      .bubble, .ai {{ line-height: 1.25; }}
      .doc b {{ line-height: 52px; }}
      .sub {{ position: absolute; left: 50px; right: 50px; top: 1236px; display: flex; justify-content: center; z-index: 10; }}
      .sub.high {{ top: 720px; }}
      .sub span {{ background: #000000cc; color: var(--ink); font: 800 64px var(--font-body); padding: 10px 30px;
        border-radius: 18px; text-align: center; line-height: 1.15; }}
      #komur {{ position: absolute; left: 50%; bottom: -30px; width: 560px; margin-left: -280px; overflow: visible; }}{world_css}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1920">
      <div class="dots"></div>{decor}
      {scenes}
{subs}{fx}
      {komur}
      <audio id="voice" src="assets/voice.m4a" data-start="0" data-duration="{total}" data-volume="1"></audio>
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {scene_anims}
      {komur_anims}
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


POST_PLATFORMS = (("youtube", "YOUTUBE SHORTS"), ("tiktok", "TIKTOK"), ("instagram", "INSTAGRAM REELS"))


def post_text(post):
    """Platform başına kopyalamaya hazır blok: aynı başlık + açıklama, o platformun etiketleri."""
    blocks = []
    for key, name in POST_PLATFORMS:
        tags = " ".join("#" + t.strip().lstrip("#") for t in post["tags"][key])
        blocks.append(f"{name}\n{post['title']}\n\n{post['description']}\n\n{tags}")
    return "\n\n\n".join(blocks) + "\n"


def write_post(cfg, out):
    """scenes.json'da post varsa videonun yanına <slug>-aciklama.txt yazar."""
    if cfg.get("post"):
        (Path(out) / f"{cfg['slug']}-aciklama.txt").write_text(post_text(cfg["post"]), encoding="utf-8")


KEEP = {"preview.mp3", "preview.key", "eleven.key", "full.mp3", "full.txt", "words.json", "timings.json"}  # seslendirme önbelleği


def render(cfg):
    """Kontrol + render; çıktı out/<slug>.mp4 ve out/<slug>-kapak.png. Sonra geçici dosyaları siler."""
    import os
    import shutil
    slug = cfg["slug"]
    # KOMUR_OUT ayarlıysa videolar oraya (Windows: D:\Kömür Video), yoksa out/
    out = Path(os.environ.get("KOMUR_OUT") or ROOT / "out")
    out.mkdir(parents=True, exist_ok=True)
    hf = [shutil.which("npx") or "npx", "--yes", "hyperframes@0.9.40"]  # which: Windows'ta npx.cmd bulur
    chk = subprocess.run(hf + ["check"], cwd=ROOT, capture_output=True, text=True)
    if chk.returncode != 0:
        raise SystemExit(chk.stdout[-3000:] + chk.stderr[-1000:])
    mp4 = out / f"{slug}.mp4"
    subprocess.run(hf + ["render", "-o", str(mp4)], cwd=ROOT, check=True, capture_output=True)
    run("ffmpeg", "-y", "-ss", str(cfg.get("cover_at", 2.0)), "-i", mp4, "-frames:v", "1",
        out / f"{slug}-kapak.png")
    write_post(cfg, out)
    shutil.rmtree(ROOT / ".hyperframes", ignore_errors=True)
    for f in TMP.iterdir():
        if f.name not in KEEP:
            f.unlink()
    print(f"video: {mp4}")


def load_config(path):
    """scenes.json'u okur; görsel dünya geçersizse ses (ElevenLabs kredisi) üretilmeden durur."""
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    try:
        worlds.get(cfg.get("world"))
    except (KeyError, TypeError):
        raise SystemExit(f"HATA: Bilinmeyen dünya {cfg.get('world')!r}. Seçenekler: {', '.join(worlds.WORLDS)}")
    return cfg


if __name__ == "__main__":
    if "--preview" in sys.argv:  # --preview [scenes.json yolu]: yalnız ilk 2 sahnenin sesi
        i = sys.argv.index("--preview") + 1
        path = sys.argv[i] if i < len(sys.argv) and not sys.argv[i].startswith("--") else ROOT / "scenes.json"
        print(f"önizleme: {build_preview(load_config(path))}")
        sys.exit(0)
    cfg = load_config(ROOT / "scenes.json")
    total = build_voice(cfg)
    bgart.ensure_icons(cfg)
    build_html(cfg, total)
    print(f"tamam: {len(cfg['scenes'])} sahne, {total:.1f} sn")
    if "--render" in sys.argv:
        render(cfg)
