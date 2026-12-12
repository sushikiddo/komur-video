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
import captions
import check_scenes
import layouts
import music
import narration
import sayi
import sfx
import tones
import speech_audio
import voice_cache
import supporting
import blocking
import storytelling
import direction
import delivery
import production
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
    return {**tones.DEFAULT_VOICE_SETTINGS, **(cfg.get("voice_settings") or {})}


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
            text = narration.spoken_text(" ".join(re.sub(r"[“”\"]", "", s["text"]).split()), cfg)
            t = None if text.lstrip().startswith("[") else tones.tag(s.get("tone"))
            out.append(f"[{t}] {text}" if t else text)
        else:
            out.append(sayi.spoken(tones.strip_tags(s["say"])))
    return out


PREVIEW_SCENES = 2


def voice_request(cfg):
    text = " ".join(spoken_scenes(cfg, True))
    return {"voice": cfg.get("voice"), **_eleven_body(cfg, text)}


def build_preview(cfg, *, mode="final", start_scene=0, end_scene=None, new_take=False, scenes_path=None, preview_dir=None):
    """Render ile aynı tam okuma/işleme; bölüm seçimi yalnız son yerel kırpmadır."""
    import copy
    import tempfile
    import uuid
    if cfg.get("engine") != "elevenlabs":
        raise SystemExit("Ses önizlemesi yalnız ElevenLabs motorunda var.")
    errors = check_scenes.validate_scene_ids(cfg.get('scenes')) + narration.validate(cfg) + supporting.validate(cfg, root=ROOT) + blocking.validate(cfg) + storytelling.validate(cfg)[0] + direction.validate(cfg) + delivery.validate(cfg) + sfx.validate(cfg,ROOT)
    if errors:
        raise ValueError("\n".join(errors))
    n = len(cfg.get("scenes", []))
    end_scene = n if end_scene is None else end_scene
    if mode not in ("raw", "final") or type(start_scene) is not int or type(end_scene) is not int or not 0 <= start_scene < end_scene <= n:
        raise ValueError("Geçersiz önizleme türü veya sahne aralığı.")
    TMP.mkdir(exist_ok=True)
    preview_dir = Path(preview_dir) if preview_dir else TMP / "previews" / uuid.uuid4().hex
    preview_dir.mkdir(parents=True, exist_ok=True)
    work = copy.deepcopy(cfg)
    with tempfile.TemporaryDirectory(prefix="work-", dir=preview_dir) as directory:
        scratch = Path(directory)
        final = scratch / "final.m4a"
        if scenes_path is None or Path(scenes_path).resolve() == (ROOT / "scenes.json").resolve():
            scenes_path = scratch / "scenes.json"
            scenes_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
        total = build_voice_whole(work, scratch=scratch, output=final, scenes_path=scenes_path, fresh=new_take)
        scenes = work["scenes"]
        start = scenes[start_scene]["start"]
        end = scenes[end_scene]["start"] if end_scene < n else total
        if mode == "raw":
            # Raw timestamps live in their own coordinate system before silence edits.
            start = work["_raw_starts"][start_scene]
            end = work["_raw_starts"][end_scene] if end_scene < n else duration(work["_raw_voice"])
        source = final if mode == "final" else work["_raw_voice"]
        pending = scratch / "preview.mp3"
        run("ffmpeg", "-y", "-i", source, "-ss", str(start), "-t", str(end-start),
            "-c:a", "libmp3lame", "-b:a", "160k", pending)
        pending.replace(preview_dir / "preview.mp3")
        report = {"take": work.get("voice_take"), "mode": mode, "start_scene": start_scene,
                  "end_scene": end_scene, "warnings": work.get("_quality", []),
                  "request_key": voice_cache.request_key(voice_request(work)),
                  "takes": voice_cache.list_takes(ROOT / ".voice-cache", voice_request(work))}
        (preview_dir / "preview.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    return preview_dir / "preview.mp3"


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


def tighten_pauses(src, words, max_pause, *, protected=(), scratch=None):
    """Uzun sessizlikleri sınıra indirir (bkz. plan_pause_cuts), kelime zamanlarını kaydırır."""
    pcm = speech_audio.read_pcm(src)
    cuts = speech_audio.quantize_cuts(speech_audio.safe_cuts(words, max_pause, speech_audio.silences(pcm), protected))
    if not cuts:
        return src
    out = (scratch or TMP) / "tight.wav"
    speech_audio.write_pcm(out, speech_audio.cut_pcm(pcm, speech_audio.RATE, cuts))
    for w in words:
        w["s"], w["e"] = speech_audio.shift_time(w["s"], cuts), speech_audio.shift_time(w["e"], cuts)
    return out


def build_voice_whole(cfg, *, scratch=None, output=None, scenes_path=None, fresh=False):
    """Tüm metni tek seferde seslendir: tonlama cümleler arasında kopmaz.
    Sahne ve altyazı zamanları sesin kendi kelime zamanlarından gelir."""
    scratch = scratch or TMP
    scratch.mkdir(parents=True, exist_ok=True)
    errors = check_scenes.validate_scene_ids(cfg.get('scenes')) + narration.validate(cfg) + supporting.validate(cfg, root=ROOT) + blocking.validate(cfg) + storytelling.validate(cfg)[0] + direction.validate(cfg) + delivery.validate(cfg) + sfx.validate(cfg,ROOT)
    if errors:
        raise ValueError("\n".join(errors))
    full, mp3, wj = scratch / "full.txt", scratch / "full.mp3", scratch / "words.json"
    eleven = cfg.get("engine") == "elevenlabs"
    spoken = spoken_scenes(cfg, eleven)
    full.write_text(" ".join(spoken), encoding="utf-8")
    if eleven:
        def generate(path):
            # Import an exact legacy cache once; never spend credits just for a cache migration.
            legacy_key = json.dumps([" ".join(spoken), cfg["voice"], cfg.get("model"), effective_voice_settings(cfg)])
            stamp, old_audio, old_words = TMP / "eleven.key", TMP / "full.mp3", TMP / "words.json"
            if not fresh and stamp.is_file() and old_audio.is_file() and old_words.is_file() and stamp.read_text(encoding="utf-8") == legacy_key:
                import shutil
                shutil.copy2(old_audio, path)
                result = json.loads(old_words.read_text(encoding="utf-8"))
            else:
                result = elevenlabs_whole(cfg, " ".join(spoken), path)
            speech_audio.validate_words(result, duration(path))
            expected = [narration.lower(re.sub(r"\W", "", w)) for w in narration.words(" ".join(spoken)) if re.search(r"\w", w)]
            actual = [narration.lower(re.sub(r"\W", "", w["w"])) for w in result]
            if expected != actual:
                raise ValueError("Ses sağlayıcısının kelimeleri metinle eşleşmiyor; kayıt kullanılmadı.")
            return result
        take, mp3, words = voice_cache.obtain(ROOT / ".voice-cache", voice_request(cfg), generate,
                                             selected=None if fresh else cfg.get("voice_take"), fresh=fresh)
        cfg["voice_take"] = take
    else:
        py = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")
        run(str(py), str(ROOT / "tts_edge.py"), cfg["voice"], cfg["rate"],
            str(full), str(mp3), str(wj))
        words = json.loads(wj.read_text(encoding="utf-8"))
    speech_audio.validate_words(words, duration(mp3))
    cfg["_raw_voice"] = str(mp3)
    cfg["_raw_starts"] = []
    protected, offset = set(), 0
    expected_counts = [[len(narration.spoken_tokens(token, cfg)) if eleven else
                        len(re.findall(r"\w+(?:'\w+)?", sayi.spoken(token)))
                        for token in display_words(scene["text"])] for scene in cfg["scenes"]]
    expected = sum(sum(counts) for counts in expected_counts)
    if expected != len(words) or any(not counts or 0 in counts for counts in expected_counts):
        raise ValueError(f"Ses/metin kelime eşleşmesi bozuk: {expected} bekleniyor, {len(words)} alındı.")
    for scene, counts in zip(cfg["scenes"], expected_counts):
        cfg["_raw_starts"].append(0 if not offset else max(words[offset-1]["e"], words[offset]["s"] - .05))
        for i, count in enumerate(counts, 1):
            offset += count
            if i in scene.get("pause_after", []):
                protected.add(offset - 1)
    if offset != len(words):
        raise ValueError(f"Ses/metin kelime eşleşmesi bozuk: {offset} bekleniyor, {len(words)} alındı.")
    mp3 = tighten_pauses(mp3, words, cfg.get("max_pause", MAX_PAUSE), protected=protected, scratch=scratch)
    k = 0
    for s in cfg["scenes"]:
        disp = display_words(s["text"])
        # ekrandaki her kelime seste kaç kelime ("5.6" -> "beş nokta altı" = 3)
        counts = [len(narration.spoken_tokens(d, cfg)) if eleven else len(re.findall(r"\w+(?:'\w+)?", sayi.spoken(d)))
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
        s["start"] = 0.0 if i == 0 else round(max(scenes[i-1]["wt"][-1][2], s["wt"][0][1] - 0.05), 3)
    total = round(duration(mp3) + TAIL, 3)
    for i, s in enumerate(scenes):
        end = scenes[i + 1]["start"] if i + 1 < len(scenes) else total
        s["dur"] = round(end - s["start"], 3)
        s["speech"] = round(s["wt"][-1][2] - s["start"], 3)
    pcm = speech_audio.read_pcm(mp3)
    cfg["_envelope"] = speech_audio.envelope(pcm)
    cfg["_quality"] = speech_audio.quality(pcm, speech_audio.RATE, words)
    for scene in cfg["scenes"]:
        for text, start, length, _ in timed_chunks(scene):
            if len(text) > 12 and length < len(text) / 26:
                cfg["_quality"].append(f"{scene['id']}: '{text}' altyazısı hızlı geçiyor; metni kısaltmayı düşün.")
    for warning in cfg["_quality"]:
        print("UYARI: " + warning)
    if output is None and scenes_path is None:
        master_voice(cfg, mp3, total)
    else:
        master_voice(cfg, mp3, total, output=output, scenes_path=scenes_path)
    return total


def _recent_music_ids(slug):
    """Son 10 videonun müzik kimlikleri (commit'lenmiş scenes.json'dan); bu videonun kendisi hariç."""
    try:
        from app import core, procs
        m = re.match(r"\d+", slug or "")
        return core.recent_music_ids(procs.video_commits(), 10, exclude_nn=int(m.group()) if m else None)
    except Exception:
        return []


def master_voice(cfg, mp3, total, *, output=None, scenes_path=None):
    """Son ses (assets/voice.m4a): -14 LUFS konuşma; kökte music/sfx varsa müzik (ducking) + efektler karışır."""
    track = None
    if isinstance(cfg.get("music"), dict) and cfg["music"].get("mood"):
        track = music.ensure_track(cfg, total, scenes_path or ROOT / "scenes.json", _recent_music_ids(cfg.get("slug", "")), root=ROOT)
    score=sfx.soundtrack(cfg,ROOT)
    events=score['events']
    track_len = duration(track) if track else None
    offset = music.start_offset(cfg.get("slug", ""), track_len, total) if track else 0.0
    vol = cfg["music"].get("volume_db", music.MUSIC_DB) if track else music.MUSIC_DB
    graph = music.mix_graph(total, track_len, offset, vol, events, tail=TAIL,
                            ambience=bool(score['ambience']),ambience_db=score['ambience_db'],quiet=score['quiet'])
    if graph is None:  # müzik de efekt de yok: eski tek adımlı komut
        run("ffmpeg", "-y", "-i", mp3, "-af", f"loudnorm=I=-14:TP=-1.5:LRA=11,apad=pad_dur={TAIL}",
            "-ar", "44100", "-c:a", "aac", "-b:a", "160k", output or ASSETS / "voice.m4a")
        return
    run(*music.mix_command(mp3, track, [e[0] for e in events], graph, output or ASSETS / "voice.m4a",ambience=score['ambience']))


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
    cfg["_envelope"] = speech_audio.envelope(speech_audio.read_pcm(ASSETS / "voice.m4a"))
    return total


# ---------- altyazı parçaları ----------
def chunks(text, max_words=5):
    tokens = [(word, i, i + 1) for i, word in enumerate(display_words(text))]
    # Legacy untimed scenes retain their original character-weighted caption cuts.
    return [" ".join(t[0] for t in group) for group in captions.group(tokens, max_words, balance_tails=False)]


def timed_chunks(scene):
    hi = layouts.layout_of(scene) == "yakin"  # kart yok, Kömür büyük: altyazı yukarıda
    end = round(scene["start"] + scene["dur"], 3)
    max_words = 2 if layouts.layout_of(scene) == "sinema" else 5  # sinemada kelime kelime büyük altyazı
    if "wt" in scene:  # gerçek kelime zamanları
        groups = captions.group(scene["wt"], max_words)
        res = []
        for gi, g in enumerate(groups):
            st = max(scene["start"], g[0][1] - 0.05) if gi else scene["start"]
            nxt = groups[gi + 1][0][1] - 0.05 if gi + 1 < len(groups) else end
            res.append((" ".join(w for w, _, _ in g), round(st, 3), round(nxt - st, 3), hi))
        return res
    parts = chunks(scene["text"], max_words)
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
        media = s.get("card_media") if isinstance(s.get("card_media"), list) else []
        def side(k, idx):
            src = media[idx] if idx < len(media) and isinstance(media[idx], str) and media[idx] else None
            photo = f'<img class="vs-photo" src="{html.escape(src, quote=True)}" alt="{html.escape(s[k]["text"], quote=True)}">' if src else ""
            return (f'<div class="vs-{k}">{photo}<b>{html.escape(s[k]["label"])}</b>'
                    f'<p>{html.escape(s[k]["text"])}</p></div>')
        return f"""
      <div class="card vs">
        {side("a", 0)}
        <div class="vs-line"></div>
        {side("b", 1)}
      </div>"""
    if s["visual"] == "chain":  # neden-sonuç zinciri (scenes.json: "steps" = 3-5 kısa adım)
        media = s.get("card_media") if isinstance(s.get("card_media"), list) else []
        def step_html(i, x):
            src = media[i] if i < len(media) and isinstance(media[i], str) and media[i] else None
            if not src:
                return f'<div class="chain-step">{html.escape(x)}</div>'
            return (f'<div class="chain-step">'
                    f'<img class="chain-photo" src="{html.escape(src, quote=True)}" alt="{html.escape(x, quote=True)}">'
                    f'<span>{html.escape(x)}</span></div>')
        steps = '<div class="chain-arrow">↓</div>'.join(step_html(i, x) for i, x in enumerate(s["steps"]))
        return f"""
      <div class="card chain">{steps}</div>"""
    if s["visual"] == "number":  # tek büyük rakam (scenes.json: "number" = {"value", "unit", "label"})
        n = s["number"]
        return f"""
      <div class="card number">
        <div class="num-label">{html.escape(n["label"])}</div>
        <div class="num-row"><b class="num-value">{number_text(n["value"], 0)}</b><span class="num-unit">{html.escape(n.get("unit", ""))}</span></div>
      </div>"""
    return VISUALS[s["visual"]]

KOMUR_SVG = """
<svg id="komur" viewBox="0 0 400 640" width="400" height="430" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <radialGradient id="iris" cx="50%" cy="38%" r="60%">
      <stop offset="0" stop-color="#f4f56a"/><stop offset="1" stop-color="#9aa51c"/>
    </radialGradient>
    <clipPath id="eye-clip-l"><circle cx="140" cy="215" r="50"/></clipPath>
    <clipPath id="eye-clip-r"><circle cx="260" cy="215" r="50"/></clipPath>
  </defs>
  <g id="leg-left">
    <path d="M155 510 Q155 555 143 594" fill="none" stroke="#171a23" stroke-width="48" stroke-linecap="round"/>
    <ellipse cx="132" cy="602" rx="43" ry="23" fill="#fffaf0"/>
    <path d="M112 605 V614 M129 606 V617" stroke="#d8d4ca" stroke-width="3" stroke-linecap="round"/>
  </g>
  <g id="leg-right">
    <path d="M245 510 Q245 555 257 594" fill="none" stroke="#171a23" stroke-width="48" stroke-linecap="round"/>
    <ellipse cx="268" cy="602" rx="43" ry="23" fill="#fffaf0"/>
    <path d="M271 606 V617 M288 605 V614" stroke="#d8d4ca" stroke-width="3" stroke-linecap="round"/>
  </g>
  <g id="komur-upper">
  <g id="tail">
    <path d="M286 480 Q358 466 376 396 Q384 354 358 336" fill="none" stroke="#2c3344" stroke-width="30" stroke-linecap="round"/>
    <path d="M286 480 Q358 466 376 396 Q384 354 358 336" fill="none" stroke="#12141b" stroke-width="24" stroke-linecap="round"/>
    <circle cx="358" cy="336" r="10" fill="#fffaf0"/>
  </g>
  <g id="arm-left">
    <path d="M105 360 Q63 390 55 448" fill="none" stroke="#171a23" stroke-width="43" stroke-linecap="round"/>
    <ellipse cx="54" cy="456" rx="25" ry="29" fill="#fffaf0"/>
    <path d="M43 457 V469 M54 460 V473" stroke="#d8d4ca" stroke-width="3" stroke-linecap="round"/>
  </g>
  <g id="arm-right">
    <path d="M295 360 Q337 390 345 448" fill="none" stroke="#171a23" stroke-width="43" stroke-linecap="round"/>
    <ellipse cx="346" cy="456" rx="25" ry="29" fill="#fffaf0"/>
    <path d="M346 460 V473 M357 457 V469" stroke="#d8d4ca" stroke-width="3" stroke-linecap="round"/>
  </g>
  <ellipse cx="200" cy="430" rx="125" ry="120" fill="#12141b"/>
  <path d="M120 330 Q200 300 280 330 L265 430 L135 430 Z" fill="#fffaf0"/>
  <g id="komur-head">
  <g id="ears">
    <g id="ear-left">
      <polygon points="78,190 62,28 182,118" fill="#171a23"/>
      <polygon points="98,165 88,72 160,122" fill="#2b303c"/>
    </g>
    <g id="ear-right">
      <polygon points="322,190 338,28 218,118" fill="#171a23"/>
      <polygon points="302,165 312,72 240,122" fill="#2b303c"/>
    </g>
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
      <g id="pupil-l">
        <ellipse cx="140" cy="218" rx="25" ry="31" fill="#0b0c10"/>
        <circle cx="128" cy="202" r="10" fill="#fff"/>
        <circle cx="150" cy="232" r="4.5" fill="#fff"/>
      </g>
      <g id="pupil-r">
        <ellipse cx="260" cy="218" rx="25" ry="31" fill="#0b0c10"/>
        <circle cx="248" cy="202" r="10" fill="#fff"/>
        <circle cx="270" cy="232" r="4.5" fill="#fff"/>
      </g>
    </g>
    <g clip-path="url(#eye-clip-l)">
      <rect id="expr-lid-l" x="86" y="160" width="108" height="62" fill="#171a23"/>
      <ellipse id="cheek-l" cx="140" cy="274" rx="56" ry="30" fill="#171a23"/>
    </g>
    <g clip-path="url(#eye-clip-r)">
      <rect id="expr-lid-r" x="206" y="160" width="108" height="62" fill="#171a23"/>
      <ellipse id="cheek-r" cx="260" cy="274" rx="56" ry="30" fill="#171a23"/>
    </g>
    <ellipse class="lid" cx="140" cy="215" rx="52" ry="52" fill="#171a23"/>
    <ellipse class="lid" cx="260" cy="215" rx="52" ry="52" fill="#171a23"/>
  </g>
  <path id="brow-left" d="M98 156 Q140 144 176 158" fill="none" stroke="#d8dce6" stroke-width="6.5" stroke-linecap="round" opacity="0.78"/>
  <path id="brow-right" d="M224 158 Q260 144 302 156" fill="none" stroke="#d8dce6" stroke-width="6.5" stroke-linecap="round" opacity="0.78"/>
  <path d="M188 272 L212 272 L200 286 Z" fill="#3a3f4c"/>
  <path id="mouth-neutral" d="M180 298 Q190 308 200 296 Q210 308 220 298" stroke="#80889c" stroke-width="5.5"
        fill="none" stroke-linecap="round"/>
  <path id="mouth-smile" d="M172 294 Q200 322 228 294" stroke="#9aa3b8" stroke-width="6"
        fill="none" stroke-linecap="round" opacity="0"/>
  <path id="mouth-serious" d="M180 304 Q200 298 220 304" stroke="#858da2" stroke-width="5.5"
        fill="none" stroke-linecap="round" opacity="0"/>
  <path id="mouth-smirk" d="M180 304 Q202 306 226 290" stroke="#9aa3b8" stroke-width="5.5"
        fill="none" stroke-linecap="round" opacity="0"/>
  <ellipse id="mouth" cx="200" cy="312" rx="13" ry="11" fill="#5a1d2a"/>
  <g id="whiskers-l" stroke="#f2f2f2" stroke-width="4.5" stroke-linecap="round">
    <line x1="150" y1="282" x2="40" y2="262"/><line x1="150" y1="294" x2="34" y2="300"/>
    <line x1="152" y1="306" x2="48" y2="338"/>
  </g>
  <g id="whiskers-r" stroke="#f2f2f2" stroke-width="4.5" stroke-linecap="round">
    <line x1="250" y1="282" x2="360" y2="262"/><line x1="250" y1="294" x2="366" y2="300"/>
    <line x1="248" y1="306" x2="352" y2="338"/>
  </g>
  </g>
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


def rule_top(world, sel, default):
    """Dünya CSS'inde `sel` kuralının top px değeri; yoksa default."""
    top = default
    for s_, body in _rules(world):
        if sel in [x.strip() for x in s_.split(",")]:
            m = re.search(r"(?<![-\w])top\s*:\s*(\d+)px", body)
            top = int(m.group(1)) if m else top
    return top


def _estimated_head_lines(head, world):
    """Başlığın ekranda kaç görsel satıra çıkacağını tahmin eder."""
    if not isinstance(head, list):
        return 0
    caps = world.head_chars
    total = 0
    for i, text in enumerate(head):
        cap = caps[min(i, len(caps) - 1)]
        words = str(text).split()
        if not words:
            continue
        lines, cur = 1, len(words[0])
        for w in words[1:]:
            if cur + 1 + len(w) <= cap:
                cur += 1 + len(w)
            else:
                lines, cur = lines + 1, len(w)
        total += lines
    return total


def _uses_head_card_flow(s, world):
    """Başlık ile kartın çakışmaması için dikey akış (.col.head-flow) kullanılacak mı?"""
    lay = layouts.layout_of(s)
    if not layouts.has_card(s) or lay == "ust":
        return False
    if s.get("support") and supporting.keeps_card(s):
        return True
    if s.get("visual") in supporting.KEEP_CARD_VISUALS:
        return True
    head = s.get("head") or []
    return len(head) > 2 or _estimated_head_lines(head, world) > 2


def dev_span(cls, text, hl=False):
    """dev düzen: kelimeler ayrı öğe olarak tek tek vurularak gelir."""
    words = text.split() or [text]
    inner = " ".join(f'<i class="dw">{html.escape(w)}</i>' for w in words)
    if hl:
        inner += '<i class="hl"></i>'
    return f'<span class="{cls}">{inner}</span>'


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
        spans = [dev_span(c, x, hl and c == "l2") for c, x in zip(("l1", "l2"), s["head"])]
    else:
        spans = [head_span(c, x, cap, hl and c == "l2")
                 for c, x, cap in zip(("l1", "l2"), s["head"], world.head_chars)]
        for extra in s["head"][2:]:
            spans.append(head_span("l2", extra, world.head_chars[1], False))
    hdef = (60, 60) if world.id == "gece" else (60, 160)
    cdef = (90, 90) if world.id == "gece" else (60, 160)
    hl_, hr_ = rule_insets(world, ".head", hdef)
    use_flow = _uses_head_card_flow(s, world)
    # dev/ust/head-flow: öğeler akış içinde dizilir; dünyanın kendi kenar boşlukları satır içi margin olarak korunur
    flow = f' style="margin:0 {hr_}px 0 {hl_}px"' if (lay in ("dev", "ust") or use_flow) else ""
    head = f'<h1 class="head"{flow} data-layout-allow-overlap>{"".join(spans)}</h1>'
    visual = visual_html(s) if layouts.has_card(s) else ""
    cls = f" lay-{lay}" if s.get("layout") == lay and lay in ("yan", "dev", "ust", "sinema") else ""
    if s.get('support'):
        cls += ' with-support'
        if supporting.keeps_card(s):
            cls += ' keep-card'
    if s.get('stage'):
        cls += ' with-stage ' + direction.theme_class(s)
    if lay == "yan":  # kart Kömür'ün karşı yanına kayar, kuyruğu Kömür'e doğru
        if layouts.komur_pos(s) in ("sag", "kose"):
            cls += " lay-yan-r"
        body, _, close = visual.rpartition("</div>")
        visual = f'{body}<i class="tail"></i></div>{close}'
    if lay == "ust":
        cl, cr = rule_insets(world, ".card", cdef)
        visual = re.sub(r'(<div class="card[^"]*")', rf'\1 style="margin:0 {cr}px 0 {cl}px"', visual, count=1)
    elif use_flow:
        if lay == "yan":
            cl, cr = (140, 190) if "lay-yan-r" in cls else (190, 140)
        else:
            cl, cr = rule_insets(world, ".card", cdef)
        visual = re.sub(r'(<div class="card[^"]*")', rf'\1 style="margin:0 {cr}px 0 {cl}px"', visual, count=1)
    if lay == "ust" and s.get("support") and supporting.keeps_card(s):
        body = f'<div class="col">{head}{visual}</div>'
    elif lay in ("ust", "dev"):
        body = f'<div class="col">{visual}{head}</div>'
    elif use_flow:
        head_top = rule_top(world, ".head", 170)
        body = f'<div class="col head-flow" style="padding-top:{head_top}px">{head}\n      {visual}</div>'
    else:
        body = f"{head}\n      {visual}"
    burst = particles_html(s["id"]) if "parcacik" in fx else ""
    burst = (bgart.art_html(s) if "_bgart" in s else "") + burst  # arka plan ikonları en arkada
    support = direction.markup(s) if s.get('stage') else supporting.markup(s)
    video_support = not s.get('stage') and s.get('support',{}).get('kind') == 'video'
    result = f"""
    <section id="sc-{s['id']}" class="clip scene{cls}" data-start="{s['start']}" data-duration="{s['dur']}">
      {burst}{'' if video_support else support}{body}
    </section>"""
    # Video timing belongs to the media itself, outside any timed scene wrapper.
    if video_support:
        result += f'<div id="support-layer-{s["id"]}" class="support-layer">{support}</div>'
    return result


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


def number_text(value, shown):
    """Rakam metni: değerin ondalık basamağı korunur, 10.000 ve üstü Türkçe binlik noktası alır."""
    decimals = len(str(value).split(".")[1]) if isinstance(value, float) else 0
    text = f"{shown:.{decimals}f}"
    whole, _, frac = text.partition(".")
    if len(whole) > 4:
        whole = f"{int(whole):,}".replace(",", ".")
    return whole + ("," + frac if frac else "")


def item_times(s, n, t, sp):
    """Sırayla gelen maddelerin zamanları; "cues" varsa her madde seste o kelime söylendiği an gelir."""
    times = [t + 0.6 + (sp - 1.2) * i / n for i in range(n)]
    words = [(re.sub(r"\W", "", w).casefold(), st) for w, st, _ in s.get("wt", [])]
    k = 0
    for i, cue in enumerate(s.get("cues", [])[:n]):
        c = cue.casefold()
        hit = next((j for j in range(k, len(words)) if words[j][0].startswith(c)), None)
        if hit is not None:
            times[i], k = max(words[hit][1] - 0.15, t + 0.3), hit + 1
    return times


def scene_js(s, world, last=False):
    t, sid = s["start"], f"#sc-{s['id']}"
    mo = world.motion
    if s.get('stage'):
        js=[f'tl.from("{sid} .l1", {{y: 12, opacity: 0, duration: 0.22}}, {t:.4f});',
            f'tl.from("{sid} .l2", {{y: 16, opacity: 0, duration: 0.26}}, {t+.08:.4f});',direction.animation(s)]
        return '\n'.join(js)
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
    if v == "number":  # rakam 0'dan değere sayarak yükselir, bitince küçük bir vurgu yapar
        n = s["number"]
        end = t + 0.5 + min(sp * 0.55, 2.4)
        decimals = len(str(n["value"]).split(".")[1]) if isinstance(n["value"], float) else 0
        js += [f'(function(){{ var o = {{v: 0}}, el = document.querySelector("{sid} .num-value"); '
               f'tl.to(o, {{v: {n["value"]}, duration: {end - t - 0.5:.2f}, ease: "power2.out", '
               # onUpdate değil modifiers: render kare kare seek eder, GSAP seek'te geri çağrıları bastırır.
               f'modifiers: {{v: function(v){{ var x = (+v).toFixed({decimals}).split("."); '
               rf'if (x[0].length > 4) x[0] = x[0].replace(/\B(?=(\d{{3}})+(?!\d))/g, "."); el.textContent = x.join(","); return v; }}}}}}, {t + 0.5:.2f}); }})();',
               f'tl.from("{sid} .num-label", {{y: 30, opacity: 0, duration: 0.35}}, {t + 0.3:.2f});',
               f'tl.fromTo("{sid} .num-value", {{scale: 1}}, {{scale: 1.12, duration: 0.18, yoyo: true, repeat: 1, '
               f'transformOrigin: "left center", immediateRender: false}}, {end:.2f});']
    if v == "chain":  # adımlar sırayla, aralarındaki ok bir önceki adımla birlikte gelir
        times = item_times(s, len(s["steps"]), t, sp)
        for i, at in enumerate(times):
            js.append(f'tl.from("{sid} .chain-step:nth-of-type({i + 1})", {{y: 50, scale: 0.85, opacity: 0, duration: 0.4, ease: "back.out(1.8)"}}, {at:.2f});')
            if i:
                js.append(f'tl.from("{sid} .chain-arrow:nth-of-type({i})", {{scaleY: 0, transformOrigin: "top center", opacity: 0, duration: 0.25}}, {at - 0.2:.2f});')
    if v == "list":
        n = len(s["items"])
        times = item_times(s, n, t, sp)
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
    if s.get('support'):
        js.append(supporting.animation(s))
    return "\n      ".join(js)


def komur_js(cfg, total, subs):
    import random
    import zlib
    rng = random.Random(zlib.crc32(str(cfg.get("slug", "komur")).encode()))
    js = []
    # nefes / hafif sallanma
    reps = max(0, math.ceil(total / 3.4))
    if not any(s.get('blocking') or s.get('stage') for s in cfg['scenes']):
        js.append(f'tl.to("#komur", {{y: -4, duration: 1.7, yoyo: true, repeat: {reps}, ease: "sine.inOut"}}, 0);')
    # göz kırpma
    js.append('tl.set("#komur .lid", {scaleY: 0, transformOrigin: "50% 0%"}, 0);')
    t = rng.uniform(1.2, 2.8)
    while t < total - 0.3:
        if not any(s.get('stage') and s['start']<=t<s['start']+s['dur'] for s in cfg['scenes']):
            js.append(f'tl.to("#komur .lid", {{scaleY: 1, duration: 0.07, yoyo: true, repeat: 1}}, {t:.2f});')
        t += rng.uniform(2.4, 5.2)
    # konuşurken ağız
    js.append('tl.set("#mouth", {scaleY: 0.03, transformOrigin: "50% 50%"}, 0);')
    envelope = cfg.get("_envelope", [])
    if not envelope:  # older timed fixtures still act from word boundaries, never a fixed cycle
        envelope = [(t, value) for s in cfg["scenes"] for _, start, end in s.get("wt", [])
                    for t, value in ((start, .6), (end, 0))]
    for t, value in sorted(envelope):
        if t < total:
            scale = round(.03 + .97 * value, 3)
            js.append(f'tl.to("#mouth", {{scaleY: {scale}, duration: 0.035, ease: "none"}}, {t:.4f});')
    if envelope:
        js.append(f'tl.to("#mouth", {{scaleY: 0.03, duration: 0.04}}, {min(total-.05, envelope[-1][0]+.04):.4f});')
    # sahne geçişlerinde bakış ve kulak oynatma
    moving = layouts.komur_active(cfg["scenes"]) or any(s.get('stage') for s in cfg['scenes'])
    staged = any(s.get('blocking') or s.get('stage') for s in cfg['scenes'])
    directed = any(s.get('stage') for s in cfg['scenes'])
    state = (540, 1.0, 1)
    for i, s in enumerate(cfg["scenes"]):
        if s.get('stage'):
            js.append(direction.mascot_animation(s,i,first=i==0))
            continue
        if directed:
            js.append(direction.reset_animation(s))
        # Look toward the scene's explanatory card, or gently toward the viewer.
        pos = layouts.komur_pos(s)
        dx = -9 if pos in ("sag", "kose") else 9 if pos == "sol" else rng.choice((-3, 0, 3))
        tone = s.get("tone")
        if tone in ("fisilti", "gizemli"):
            dx *= .5
        elif tone == "saskin":
            dx = 0  # surprise faces the viewer, with a small anticipatory head take
        tilt = {"fisilti": -1.2, "gizemli": -.8, "merakli": 1.2, "saskin": -2.2,
                "heyecanli": 1.8, "gulerek": 1.3, "alayci": -1.4}.get(tone, 0)
        if not s.get('blocking'):
            js.append(f'tl.to("#komur", {{rotate: {tilt}, transformOrigin: "50% 100%", duration: 0.35}}, {s["start"]:.3f});')
        if not s.get('blocking'):
            js.append(f'tl.to("#pupils", {{x: {dx}, duration: 0.25}}, {s["start"]:.2f});')
        if s.get('blocking'):
            js.append(blocking.animation(s, i, first=i==0))
        elif moving:  # sahne düzeni/konumu istenmiş: Kömür yeni yere kayar (gizli: kenardan çıkar, sonra girer)
            if staged:
                js.append(blocking.rest_animation(s))
            state = layouts.komur_state(s, state)
            cx, sc, flip = state
            props = f'x: {cx - layouts.KOMUR_W / 2:g}, scaleX: {flip * sc:g}, scaleY: {sc:g}, transformOrigin: "50% 100%"'
            if staged:
                props += ', y: 0'
            if i == 0:
                js.append(f'tl.set("#komur", {{{props}}}, {s["start"]:.2f});')
            else:
                js.append(f'tl.to("#komur", {{{props}, duration: 0.5, ease: "power3.inOut"}}, {s["start"]:.2f});')
        else:
            # görseli olmayan sahnede Kömür büyüyüp öne çıkar
            scale = 1.55 if s["visual"] == "none" else 1
            js.append(f'tl.to("#komur", {{scale: {scale}, transformOrigin: "50% 100%", duration: 0.45, '
                      f'ease: "back.out(1.6)"}}, {s["start"]:.2f});')
        if not s.get('blocking'):
            js.append(f'tl.to("#ears", {{rotate: {dx / 4}, transformOrigin: "50% 100%", duration: 0.12, yoyo: true, repeat: 1}}, {s["start"]:.2f});')
            js.append('\n'.join(blocking.expression_reset(s['start'])))
            js.append(blocking.expression_animation(s))
            if layouts.layout_of(s)=='sinema':js.append(blocking.cinema_reactions(s))
        for index in ([] if s.get('blocking') else s.get("emphasis", [])):
            if index <= len(s.get("wt", [])):
                at = s["wt"][index-1][1]
                js.append(f'tl.to("#komur", {{rotate: {rng.choice((-1.4, 1.4))}, transformOrigin: "50% 100%", duration: 0.14, yoyo: true, repeat: 1}}, {at:.3f});')
    return "\n      ".join(js)


def komur_svg(world):
    if not world.accessory:
        return KOMUR_SVG
    # Hats/glasses follow the face; the poster world's bow tie follows the torso.
    accessory=f'<g id="acc">{world.accessory}</g>'
    closing="  </g>\n  </g>\n</svg>"
    attached=("  </g>\n"+accessory+"\n  </g>\n</svg>" if world.id=='poster'
              else accessory+"\n"+closing)
    return KOMUR_SVG.replace(closing,attached)


# Düzen kuralları dünya CSS'inden sonra gelir ve daha özeldir (#root .scene.lay-*): dünyanın
# renk ve yazı tipini korur, yalnız yerleşimi ezer.
ENGINE_CSS = """#cam { position: absolute; inset: 0; }
      .pxs { position: absolute; left: 540px; top: 820px; width: 0; height: 0; z-index: 5; pointer-events: none; }
      .pt { position: absolute; left: 0; top: 0; opacity: 0; }
      .dw { display: inline-block; }
      .hlw { position: relative; display: inline-block; font-style: inherit; }
      .hl { position: absolute; left: 0; right: 0; bottom: -6px; height: 14px; border-radius: 7px; background: var(--accent); }
      #root .scene.lay-dev .col { position: absolute; left: 0; right: 0; top: 150px; height: 870px; max-height: 870px;
        display: flex; flex-direction: column; justify-content: center; }
      #root .scene.lay-dev .col > .head { position: relative; top: 0; left: 0; right: 0; width: auto; line-height: 1.25; flex: none; }
      #root .scene.lay-dev .head.dev-fit { text-align: left; }
      #root .scene.lay-dev .head.dev-fit-short { white-space: nowrap; }
      #root .scene.lay-dev .head.dev-fit * { transform: none !important; }
      #root .scene.lay-dev .head span { padding: 6px 0; }
      #root .scene.lay-dev .l2 { position: relative; }
      #root .scene.lay-yan .card { left: 190px; right: 140px; padding: 40px 36px; }
      #root .scene.lay-yan-r .card { left: 140px; right: 190px; }
      #root .scene.lay-yan .tail { position: absolute; left: 40px; bottom: -40px; width: 0; height: 0;
        border-right: 46px solid transparent; border-top: 42px solid var(--card); }
      #root .scene.lay-yan-r .tail { left: auto; right: 40px; border-right: 0; border-left: 46px solid transparent; }
      #root .scene.lay-ust .col { position: absolute; inset: 0; display: flex; flex-direction: column;
        padding: 200px 90px 0; gap: 70px; }
      #root .scene.lay-ust .col > .card, #root .scene.lay-ust .col > .head { position: relative; top: 0; left: 0;
        right: 0; width: auto; margin-left: 0 !important; margin-right: 0 !important; }"""

FLOW_CSS = """#root .scene .col.head-flow { position: absolute; inset: 0; display: flex; flex-direction: column;
        gap: 40px; z-index: 2; }
      #root .scene .col.head-flow > .head, #root .scene .col.head-flow > .card { position: relative; top: 0; left: 0;
        right: 0; width: auto; }"""

# Kömür tek öğe: dünyanın kendi konumunu bırakıp x ile yerleştirilir (GSAP x/scaleX/scaleY)
KOMUR_CSS = f"#root #komur {{ left: 0; right: auto; margin-left: 0; width: {layouts.KOMUR_W}px; bottom: -30px; }}"

VS_CSS = """.vs { display: flex; flex-direction: column; gap: 22px; }
      .vs b { display: inline-block; font: 400 46px var(--font-display); padding: 6px 22px; border-radius: 14px;
        background: var(--accent); color: var(--accent-ink, #151821); border-left: 16px solid; }
      .vs-a b { border-left-color: var(--pill-3, #b2442e); } .vs-b b { border-left-color: var(--pill-1, #2f8f6b); }
      .vs p { margin-top: 12px; font: 700 48px/1.2 var(--font-body); }
      .vs-line { height: 8px; border-radius: 4px; background: var(--line, #cfc6b2); }
      .vs-photo { display: block; width: 100%; height: 240px; object-fit: cover; border-radius: 16px; margin-bottom: 12px; }
      .card.vs:has(.vs-photo) { display: grid; grid-template-columns: minmax(0, 1fr) 6px minmax(0, 1fr); align-items: stretch; padding: 28px 34px; gap: 20px; }
      .card.vs:has(.vs-photo) .vs-line { width: 6px; height: auto; align-self: stretch; }
      .card.vs:has(.vs-photo) b { font-size: 34px; padding: 4px 16px; }
      .card.vs:has(.vs-photo) p { font-size: 40px; line-height: 1.18; margin-top: 8px; }"""


CHAIN_CSS = """.chain { display: flex; flex-direction: column; align-items: stretch; }
      .chain-step { display: flex; align-items: center; gap: 26px; font: 700 50px/1.15 var(--font-body); padding: 18px 26px;
        border-radius: 22px; background: var(--card-soft, rgba(0,0,0,.05)); border-left: 14px solid var(--accent); }
      .chain-arrow { align-self: center; font: 800 52px/1 var(--font-body); color: var(--accent); padding: 4px 0; }
      .chain-photo { flex: none; display: block; width: 150px; height: 150px; object-fit: cover; border-radius: 16px; }
      .card.chain:has(.chain-photo) { padding: 20px 28px; }
      .card.chain:has(.chain-photo) .chain-step { font-size: 46px; padding: 12px 20px; gap: 22px; }
      .card.chain:has(.chain-photo) .chain-arrow { font-size: 36px; padding: 2px 0; }"""


NUMBER_CSS = """.number { display: flex; flex-direction: column; gap: 10px; align-items: flex-start; }
      .num-label { font: 800 40px var(--font-body); color: #6b6f7a; text-transform: uppercase; letter-spacing: 3px; }
      .num-row { display: flex; align-items: baseline; gap: 22px; }
      .num-value { font: 400 220px/1 var(--font-display); color: var(--card-ink, var(--ink)); }
      .num-unit { font: 800 64px var(--font-body); }"""


DEV_FIT_JS = """(function () {
        function fitHeadings() {
          document.querySelectorAll(".scene.lay-dev .col").forEach((col) => {
            const head = col.querySelector(".head");
            const lines = head.querySelectorAll(":scope > span");
            const scene = col.closest(".scene");
            const display = scene.style.display;
            if (display === "none") scene.style.display = "";
            try {
              // Pay: yazı gölgesi, vurgu çizgisi ve dünya dekorları.
              const maxHeight = col.clientHeight - 32;
              if (maxHeight <= 0) return;
              // Soldan ölçerek iki yana dağılan yatay taşmayı tek kenarda yakala.
              head.classList.add("dev-fit");
              function fits(zoom) {
                lines.forEach((line) => { line.style.zoom = zoom; });
                return head.offsetHeight <= maxHeight && head.scrollWidth <= head.clientWidth;
              }

              // Kısa başlığı dünyanın normal yazısıyla tanı, story-film puntolarıyla değil.
              const shortZoom = 2;
              head.classList.add("dev-fit-short");
              const fitsOnTwoLines = fits(shortZoom);
              head.classList.remove("dev-fit-short");
              if (fitsOnTwoLines && fits(shortZoom)) return;

              let low = 0;
              let high = shortZoom;
              while (fits(high)) {
                low = high;
                high *= 2;
              }
              for (let i = 0; i < 16; i++) {
                const zoom = (low + high) / 2;
                if (fits(zoom)) low = zoom;
                else high = zoom;
              }
              fits(low);
            } finally {
              head.classList.remove("dev-fit", "dev-fit-short");
              scene.style.display = display;
            }
          });
        }

        fitHeadings();
        // Önizleme zaman çizelgesini hemen kullanır. Geç gelen yerel fontların
        // gerçek metrikleriyle, GSAP dönüşümlerini ölçüme katmadan tekrar sığdır.
        if (document.fonts.status === "loading") document.fonts.ready.then(fitHeadings);
      })();"""


def build_html(cfg, total, *, output_root=None, include_captions=True):
    import copy
    cfg=copy.deepcopy(cfg)
    direction.prepare(cfg)
    world = worlds.get(cfg.get("world"))
    subs = [c for s in cfg["scenes"] for c in timed_chunks(s)]
    markup, emphasis_js, sub_index = [], [], 0
    for si, scene in enumerate(cfg["scenes"]):
        word_index = 0
        for p, st, d, hi in timed_chunks(scene):
            content = []
            for word in p.split():
                word_index += 1
                escaped = html.escape(word)
                if word_index in scene.get("emphasis", []):
                    ident = f"em-{si}-{word_index}"
                    content.append(f'<b id="{ident}">{escaped}</b>')
                    at = scene.get("wt", [])[word_index-1][1] if "wt" in scene else st
                    emphasis_js.append(f'tl.to("#{ident}", {{color: "{"#ffd54a" if layouts.layout_of(scene) == "sinema" else "var(--accent)"}", duration: 0.08}}, {at:.3f});')
                else:
                    content.append(escaped)
            markup.append(f'<div id="sub-{sub_index}" class="clip sub{" high" if hi else ""}{" stage-sub" if scene.get("stage") else ""}{" cinema-sub" if layouts.layout_of(scene)=="sinema" else ""}{" card-sub" if scene.get("support") and supporting.keeps_card(scene) else ""}" data-start="{st}" data-duration="{d}"><span>{" ".join(content)}</span></div>')
            if layouts.layout_of(scene) == "sinema":
                emphasis_js.append(f'tl.from("#sub-{sub_index} span", {{scale: 0.82, opacity: 0, duration: 0.14, ease: "back.out(2)"}}, {st:.3f});')
            sub_index += 1
    sub_html = "\n".join(markup) if include_captions else ''
    if not include_captions:emphasis_js=[]
    sc = cfg["scenes"]
    scenes = "".join(scene_html(s, world) for s in sc)
    scene_anims = "\n      ".join(scene_js(s, world, last=i == len(sc) - 1) for i, s in enumerate(sc))
    if cfg.get("cat_motion") is True and sc:
        from cat_motion import entrance
        actor, acting = entrance(sc[0])
        scenes += actor
        scene_anims += acting
    if any({"itis", "kayma"} & set(layouts.fx_of(s)) for s in sc):  # kamera sarmalayıcısı (Kömür ve altyazı dışında)
        scenes = f'<div id="cam">{scenes}\n    </div>'
        scene_anims = 'tl.set("#cam", {transformOrigin: "50% 45%"}, 0);\n      ' + scene_anims
    css = []
    if layouts.engine_active(sc):
        css.append(ENGINE_CSS)
    if any(_uses_head_card_flow(s, world) for s in sc):
        css.append(FLOW_CSS)
    if layouts.komur_active(sc) or any(s.get('stage') for s in sc):
        css.append(KOMUR_CSS)
    if any(s["visual"] == "vs" for s in sc):
        css.append(VS_CSS)
    if any(s["visual"] == "number" for s in sc):
        css.append(NUMBER_CSS)
    if any(s["visual"] == "chain" for s in sc):
        css.append(CHAIN_CSS)
    if any("_bgart" in s for s in sc):
        css.append(bgart.ART_CSS)
    if any(s.get('support') or s.get('stage') for s in sc):
        css.append(supporting.CSS)
    if any(s.get('stage') for s in sc):
        css.append(direction.CSS)
        css.append('#root.story-film .sub.stage-sub {top:1120px;left:120px;right:300px;} #root.story-film .sub.stage-sub span {font-size:44px;line-height:1.15;} #root #komur {z-index:8;} #root.story-film .scene.with-stage .head {top:300px;}')
    if any(s.get('support') or s.get('stage') for s in sc):
        css.append('#root.story-film .lab-tag { display: none; }')
        css.append('#root.story-film .mast {top:100px;left:120px;right:120px;z-index:9;background:var(--paper);}')
        css.append('#root.story-film .mast span {display:none;}')
    profile_css = delivery.css(cfg)
    if profile_css:
        css.append(profile_css)
    engine_css = "".join("\n      " + c for c in css)
    # Acting scenes cut on the word clock; a world's full-frame flash would hide the action.
    transition = 'none' if any(s.get('stage') or s.get('support',{}).get('presentation')=='scene' for s in sc) else world.transition
    fx_js = worlds.transition_js(transition, [(s["start"], f"#sc-{s['id']}") for s in cfg["scenes"]])
    if fx_js:
        fx_js = "\n      " + fx_js
    dev_fit_js = DEV_FIT_JS + "\n      " if any(layouts.layout_of(s) == "dev" for s in sc) else ""
    page = TEMPLATE.format(
        title=html.escape(cfg["title"]), total=total, scenes=scenes, subs=sub_html,
        root_class=' class="story-film"' if any(s.get('support') or s.get('stage') for s in sc) else '',
        komur=komur_svg(world), world_css=worlds.world_css(world) + engine_css, decor=world.decor,
        fx='\n      <div id="fx"></div>' if transition != "none" else "",
        dev_fit_js=dev_fit_js,
        scene_anims=scene_anims + fx_js, komur_anims=komur_js(cfg, total, subs) + "\n" + "\n".join(emphasis_js))
    page = "\n".join(line.rstrip() for line in page.splitlines()) + "\n"
    destination = Path(output_root) if output_root is not None else ROOT
    timings = destination / '.build' if output_root is not None else TMP
    destination.mkdir(parents=True,exist_ok=True)
    timings.mkdir(parents=True,exist_ok=True)
    (destination / "index.html").write_text(page, encoding="utf-8")
    (timings / "timings.json").write_text(json.dumps(cfg["scenes"], ensure_ascii=False, indent=1), encoding="utf-8")


TEMPLATE = """<!doctype html>
<html lang="tr" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <title>{title}</title>
    <script src="assets/vendor/gsap-3.15.0.min.js"></script>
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
    <div id="root"{root_class} data-composition-id="main" data-start="0" data-duration="{total}" data-width="1080" data-height="1920">
      <div class="dots"></div>{decor}
      {scenes}
{subs}{fx}
      {komur}
      <audio id="voice" src="assets/voice.m4a" data-start="0" data-duration="{total}" data-volume="1"></audio>
    </div>
    <script>
      {dev_fit_js}window.__timelines = window.__timelines || {{}};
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
        (Path(out) / f"{cfg['slug']}-aciklama.txt").write_text(post_text(supporting.attributed_post(cfg)), encoding="utf-8")


def render(cfg):
    """Kontrol + render; çıktı out/<slug>.mp4 ve out/<slug>-kapak.png. Sonra geçici dosyaları siler."""
    import os
    import shutil
    slug = cfg["slug"]
    # KOMUR_OUT ayarlıysa videolar oraya (Windows: D:\Kömür Video), yoksa out/
    out = Path(os.environ.get("KOMUR_OUT") or ROOT / "out")
    out.mkdir(parents=True, exist_ok=True)
    hf = [shutil.which("npx") or "npx", "--yes", "hyperframes@0.9.104"]  # tested Windows render release
    chk = subprocess.run(hf + ["check"], cwd=ROOT, capture_output=True, text=True)
    if chk.returncode != 0:
        raise SystemExit(chk.stdout[-3000:] + chk.stderr[-1000:])
    mp4 = out / f"{slug}.mp4"
    subprocess.run(hf + ["render", "-o", str(mp4)], cwd=ROOT, check=True, capture_output=True)
    length = duration(mp4)
    if not math.isfinite(length) or length <= 0:
        raise ValueError('Render edilmiş videonun süresi okunamadı.')
    requested = cfg.get('cover_at', 2.0)
    if type(requested) not in (int, float) or not math.isfinite(requested) or requested < 0:
        raise ValueError('Geçersiz kapak zamanı.')
    cover_at = min(requested, max(0., length - .08))
    cover = out / f"{slug}-kapak.png"
    run("ffmpeg", "-y", "-ss", str(cover_at), "-i", mp4, "-frames:v", "1", cover)
    if not cover.is_file() or not cover.stat().st_size:
        raise ValueError('Kapak resmi oluşturulamadı.')
    write_post(cfg, out)
    for f in TMP.iterdir():
        # .build also holds live server logs and previews owned by other components.
        owned = f.name in ('gap.wav','list.txt','tight.wav') or re.fullmatch(r's\d+\.(?:raw\.aiff|raw|wav)',f.name)
        if f.is_file() and owned:
            try:f.unlink()
            except OSError:print(f'UYARI: Geçici dosya kullanımda, korundu: {f.name}')
    print(f"video: {mp4}")


def _hyperframes(args,cwd=None):
    import shutil
    args=list(map(str,args))
    if args and args[0]=='check' and '--json' not in args:args.append('--json')
    command=[shutil.which('npx') or 'npx','--yes','hyperframes@0.9.104',*args]
    result=subprocess.run(command,cwd=cwd or ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace')
    if result.returncode:
        if args and args[0]=='check':
            try:
                report=json.loads(result.stdout)
                failures=[f for section in report.values() if isinstance(section,dict)
                          for f in section.get('findings',[]) if f.get('severity')=='error']
                if failures:
                    detail='; '.join(f'{f.get("code","kontrol")}: {f.get("text") or f.get("selector","")} — {f.get("message","")}'
                                     for f in failures[:4])
                    raise ValueError('HyperFrames kompozisyon kontrolü başarısız: '+detail)
            except (json.JSONDecodeError,AttributeError,TypeError):pass
        raise ValueError('HyperFrames işlemi başarısız: '+(result.stdout[-1800:]+result.stderr[-600:]))


def produce(cfg):
    """Checkpoint the job; only verified complete packages replace prior good outputs."""
    import copy,os
    cfg=copy.deepcopy(cfg)
    cfg.setdefault('delivery',{'platform':'universal','clean':True,'subtitles':True})
    errors=delivery.validate(cfg)+sfx.validate(cfg,ROOT)
    if errors:raise ValueError('\n'.join(errors))
    import visuals
    visual_warnings=visuals.prepare(ROOT,cfg,lambda message:print(message,flush=True))
    supporting.resolve(cfg,root=ROOT)
    out=Path(os.environ.get('KOMUR_OUT') or ROOT/'out');out.mkdir(parents=True,exist_ok=True)
    TMP.mkdir(parents=True,exist_ok=True);ASSETS.mkdir(parents=True,exist_ok=True)
    # Icons are free; fetch them before the job fingerprint so a resume sees the same inputs.
    bgart.ensure_icons(cfg,root=ROOT)
    cached=production.cost(ROOT,cfg)['cached']
    with production.Run(ROOT,cfg,out=out,cached=cached) as job:
        timed_file=job.folder/'timed.json'
        if job.valid('package'):
            manifest=next((m for m in delivery.list_outputs(ROOT,out) if m['id']==job.data['meta'].get('delivery_id')),None)
            if manifest:
                job.finish();return manifest
        if job.valid('voice'):
            cfg=json.loads(timed_file.read_text(encoding='utf-8'));total=job.data['meta']['duration']
            print('Tamamlanan ses ve kelime zamanları yeniden kullanılıyor.',flush=True)
        else:
            job.begin('voice',spend_possible=not cached)
            print('Tam metin ses ve kelime zamanları hazırlanıyor.',flush=True)
            total=build_voice_whole(cfg,scenes_path=ROOT/'scenes.json')
            production.atomic_json(timed_file,cfg)
            job.complete('voice',[ASSETS/'voice.m4a',timed_file],{'duration':total,'take':cfg.get('voice_take')})
        # timed.json may predate the icon data; the clean video needs it even when compose is reused.
        bgart.ensure_icons(cfg,root=ROOT)
        if not job.valid('compose'):
            job.begin('compose');print('Görüntü kompozisyonu hazırlanıyor.',flush=True)
            build_html(cfg,total,include_captions=cfg['delivery'].get('subtitles',True))
            job.complete('compose',[ROOT/'index.html'])
        if not job.valid('check'):
            job.begin('check');print('Kompozisyon kontrolü yapılıyor.',flush=True)
            _hyperframes(['check']);job.complete('check',[ROOT/'index.html'])
        pending=job.folder/'rendered.mp4'
        if not job.valid('encode'):
            job.begin('encode');print('MP4 kodlanıyor.',flush=True)
            _hyperframes(['render','-o',pending]);job.complete('encode',[pending])
        job.begin('package');print('Bitmiş medya ve platform paketi denetleniyor.',flush=True)
        report=delivery.inspect(pending,total)
        report['warnings'].extend(cfg.get('_quality',[]))
        report['warnings'].extend(visual_warnings)
        report['warnings'].extend(direction.continuity_warnings(cfg))
        for scene in cfg['scenes']:
            for text,start,span,_ in timed_chunks(scene):
                if span<min(1.05,.5+.3*len(text.split())):
                    report['warnings'].append(f'{start:.2f} sn: “{text}” altyazısını telefon hızında kontrol et.')
        if report['errors']:
            production.atomic_json(job.folder/'quality.json',report)
            raise ValueError('Çıktı denetimi başarısız: '+' '.join(report['errors']))
        clean=None
        if cfg['delivery'].get('clean',True):
            clean=job.folder/'clean.mp4';clean_folder=job.folder/'clean-composition'
            build_html(cfg,total,output_root=clean_folder,include_captions=False)
            delivery.render_assets(ROOT,clean_folder,(clean_folder/'index.html').read_text(encoding='utf-8'))
            _hyperframes(['check'],cwd=clean_folder);_hyperframes(['render','-o',clean],cwd=clean_folder)
            clean_report=delivery.inspect(clean,total)
            if clean_report['errors']:raise ValueError('Temiz çıktı denetimi başarısız: '+' '.join(clean_report['errors']))
            report['clean']=clean_report
        cover=job.folder/'cover.png';requested=cfg.get('cover_at',2.)
        if type(requested) not in (int,float) or not math.isfinite(requested) or requested<0:raise ValueError('Geçersiz kapak zamanı.')
        cover_done = False
        if cfg.get('cover_mode', 'frame') == 'poster':
            try:
                import cover as cover_mod
                cover_mod.render_cover(cfg, cover, root=ROOT)
                cover_done = cover.is_file() and cover.stat().st_size > 0
            except (OSError, ValueError, RuntimeError):
                cover_done = False
        if not cover_done:
            run('ffmpeg','-y','-ss',str(min(requested,max(0,total-.08))),'-i',pending,'-frames:v','1',cover)
        if not cover.is_file() or not cover.stat().st_size:raise ValueError('Kapak üretilemedi.')
        job.check_cancel()
        manifest=delivery.publish(ROOT,out,cfg,cfg,pending,clean,cover,report,job.folder)
        public=check_scenes.public_config(cfg)
        for scene in public['scenes']:
            for name in ('wt','start','dur','speech'):scene.pop(name,None)
        production.atomic_json(ROOT/'scenes.json',public)
        path=ROOT/'.studio/deliveries'/f'{manifest["id"]}.json'
        artifacts=[path,*[Path(item['path']) for item in json.loads(path.read_text(encoding='utf-8'))['files'].values()]]
        job.complete('package',artifacts,{'delivery_id':manifest['id']})
        job.finish()
        # Only video, cover and upload text stay; reports, subtitles, package and work files go.
        manifest=delivery.prune(ROOT,out,manifest['id'])
        kept=json.loads(path.read_text(encoding='utf-8'))['files'].values()
        job.tidy([path,*[Path(item['path']) for item in kept]])
        # The report file is pruned above, so the console is the only place these survive.
        for warning in report['warnings']:print(f'UYARI: {warning}',flush=True)
        print(f'video: {out / (cfg["slug"]+".mp4")}',flush=True)
        return manifest


def load_config(path):
    """scenes.json'u okur; görsel dünya geçersizse ses (ElevenLabs kredisi) üretilmeden durur."""
    cfg = check_scenes.public_config(json.loads(Path(path).read_text(encoding="utf-8")))
    root_errors = check_scenes.validate_root(cfg)
    if root_errors:
        raise ValueError('\n'.join(root_errors))
    errors = check_scenes.validate_slug(cfg) + check_scenes.validate_scenes(cfg['scenes'])[0] + narration.validate(cfg) + supporting.validate(cfg,root=ROOT) + blocking.validate(cfg) + storytelling.validate(cfg)[0] + direction.validate(cfg) + delivery.validate(cfg) + sfx.validate(cfg,ROOT)
    if errors:
        raise ValueError('\n'.join(errors))
    try:
        worlds.get(cfg.get("world"))
    except (KeyError, TypeError):
        raise SystemExit(f"HATA: Bilinmeyen dünya {cfg.get('world')!r}. Seçenekler: {', '.join(worlds.WORLDS)}")
    return cfg


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", nargs="?", const=str(ROOT / "scenes.json"))
    parser.add_argument("--preview-mode", choices=("raw", "final"), default="final")
    parser.add_argument("--from-scene", type=int, default=0)
    parser.add_argument("--to-scene", type=int)
    parser.add_argument("--new-take", action="store_true")
    parser.add_argument("--preview-dir", type=Path)
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args()
    if args.preview:
        print(f"önizleme: {build_preview(load_config(args.preview), mode=args.preview_mode, start_scene=args.from_scene, end_scene=args.to_scene, new_take=args.new_take, scenes_path=Path(args.preview), preview_dir=args.preview_dir)}")
        sys.exit(0)
    cfg = load_config(ROOT / "scenes.json")
    if args.render:
        try:produce(cfg)
        except production.Cancelled as exc:print(str(exc));sys.exit(2)
        sys.exit(0)
    supporting.resolve(cfg,root=ROOT)
    if any(s.get('support',{}).get('kind')=='catalog' for s in cfg['scenes']):
        stored={**cfg,'scenes':[{k:v for k,v in s.items() if not k.startswith('_')} for s in cfg['scenes']]}
        (ROOT/'scenes.json').write_text(json.dumps(stored,ensure_ascii=False,indent=2),encoding='utf-8')
    total = build_voice(cfg)
    bgart.ensure_icons(cfg)
    build_html(cfg, total)
    print(f"tamam: {len(cfg['scenes'])} sahne, {total:.1f} sn")
    if args.render:
        render(cfg)
