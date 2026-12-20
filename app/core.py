from __future__ import annotations

import json
from pathlib import Path
import re

import check_scenes
import layouts
import tones
import storytelling
import brand
from app.local_voice import normalize_voice

FIXED_KEYS = ("cover_at", "gap")


def next_number(out_dir: Path | None, git_log: str, current_slug: str) -> int:
    """
    out_dir içindeki NN-*.mp4, git_log içindeki Video NN ve current_slug'ın
    NN'inden en büyüğü + 1 değerini döner; out_dir None veya yoksa atlanır.
    """
    numbers: list[int] = []

    if out_dir is not None:
        p_dir = Path(out_dir)
        if p_dir.is_dir():
            for p in p_dir.glob("[0-9][0-9]-*.mp4"):
                m = re.match(r"^(\d{2})-", p.name)
                if m:
                    numbers.append(int(m.group(1)))

    if git_log:
        for m in re.finditer(r"Video\s+(\d+)", git_log):
            numbers.append(int(m.group(1)))

    if current_slug:
        m = re.match(r"^(\d+)", current_slug)
        if m:
            numbers.append(int(m.group(1)))

    return max(numbers, default=0) + 1


def previous_videos(out_dir: Path | None, git_log: str) -> list[str]:
    """
    Önceki slug/başlık listesini döndürür (yazar istemine girer).
    """
    items: list[str] = []

    if out_dir is not None:
        p_dir = Path(out_dir)
        if p_dir.is_dir():
            for p in sorted(p_dir.glob("[0-9][0-9]-*.mp4")):
                items.append(p.stem)

    if git_log:
        for line in git_log.splitlines():
            line_clean = line.strip()
            m = re.search(r"(Video\s+\d+.*)", line_clean)
            if m:
                items.append(m.group(1).strip())

    seen: set[str] = set()
    unique_items: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            unique_items.append(item)

    return unique_items


def localize_voice(draft: dict, *, voice: str | None = None) -> dict:
    """Upgrade older drafts and keep takes only for matching local requests."""
    result = dict(draft)
    name = normalize_voice(draft.get("voice") if voice is None else voice)
    if (draft.get("engine"), draft.get("model"), draft.get("voice")) != ("voicestudio", "omnivoice-q8", name):
        result.pop("voice_take", None)
    result.update(engine="voicestudio", model="omnivoice-q8", voice=name)
    result.pop("voice_settings", None)
    return result


def apply_fixed(draft: dict, committed: dict) -> dict:
    """Apply stable channel settings and the draft's chosen local voice."""
    result = localize_voice(draft)
    for key in FIXED_KEYS:
        if key in committed:
            result[key] = committed[key]
    for key in ("max_pause", "pronunciations"):
        if key not in result and key in committed:
            result[key] = committed[key]
    return result


def prepare_story(draft: dict, committed: dict, idea: str, *, voice: str | None = None) -> dict:
    """Preserve explicit studio direction across writer, repair and audit."""
    result = apply_fixed(draft, committed)
    result["voice"] = normalize_voice(voice)
    result.pop("voice_take", None)
    if idea.startswith("[Hareketli Kömür]"):
        import visuals
        bible = result.get("visual_bible")
        if not visuals.is_hybrid(result):
            description = bible if isinstance(bible, str) else ""
            result["visual_bible"] = (visuals.HYBRID_PREFIX + " " + description)[:320]
        result.update(cat_motion=True, cover_mode="poster")
    return sync_say(result)


def sync_say(draft: dict) -> dict:
    """
    Her sahnede say = text eşitler.
    """
    result = dict(draft)
    if "scenes" in draft and isinstance(draft["scenes"], list):
        new_scenes = []
        for scene in draft["scenes"]:
            if isinstance(scene, dict):
                s = dict(scene)
                if "text" in s:
                    s["say"] = s["text"]
                # build.py her cue için bir madde zamanı bekler; fazla cue render'ı çökertir.
                if isinstance(s.get("cues"), list) and isinstance(s.get("items"), list):
                    s["cues"] = s["cues"][: len(s["items"])]
                new_scenes.append(s)
            else:
                new_scenes.append(scene)
        result["scenes"] = new_scenes
    return result


def diff_scenes(old: dict, new: dict) -> list[dict]:
    """
    Sahne id'sine göre head, text, ask, note, file, title, items alanlarındaki farklar;
    silinen/eklenen sahneler için field: "sahne".
    """
    diffs: list[dict] = []
    old_scenes_list = old.get("scenes", []) if isinstance(old, dict) else []
    new_scenes_list = new.get("scenes", []) if isinstance(new, dict) else []

    old_scenes = {s["id"]: s for s in old_scenes_list if isinstance(s, dict) and "id" in s}
    new_scenes = {s["id"]: s for s in new_scenes_list if isinstance(s, dict) and "id" in s}

    compare_fields = ("head", "text", "ask", "note", "file", "title", "items", "tone",
                      "beat", "support", "visual_plan", "blocking", "stage", "emphasis", "pause_after")

    for s_id, s_old in old_scenes.items():
        if s_id not in new_scenes:
            diffs.append({
                "scene": s_id,
                "field": "sahne",
                "old": s_old,
                "new": None,
                "why": "",
            })
        else:
            s_new = new_scenes[s_id]
            for field in compare_fields:
                val_old = s_old.get(field)
                val_new = s_new.get(field)
                if val_old != val_new:
                    diffs.append({
                        "scene": s_id,
                        "field": field,
                        "old": val_old,
                        "new": val_new,
                        "why": "",
                    })

    for s_id, s_new in new_scenes.items():
        if s_id not in old_scenes:
            diffs.append({
                "scene": s_id,
                "field": "sahne",
                "old": None,
                "new": s_new,
                "why": "",
            })

    return diffs


def parse_check(output: str, exit_code: int) -> dict:
    """
    Check çıktısındaki hataları ve uyarıları ayrıştırır.
    """
    errors: list[str] = []
    warnings: list[str] = []
    for line in output.splitlines():
        line_clean = line.strip()
        if line_clean.startswith("HATA:"):
            errors.append(line_clean)
        elif line_clean.startswith("UYARI:"):
            warnings.append(line_clean)

    return {
        "ok": exit_code == 0,
        "errors": errors,
        "warnings": warnings,
    }


def _described(values, desc: dict) -> str:
    return "\n".join(f"{v}: {desc[v]}" for v in values)


def writer_prompt(idea: str, nn: int, previous: list[str], template: str,
                  worlds: list[tuple[str, str]] | None = None,
                  styles: list[tuple[str, str, str]] | None = None, root=None) -> str:
    """
    Yazar istemini yer tutucuları doldurarak oluşturur. nn iki haneli formatlanır.
    worlds: seçilebilecek görsel dünyalar (kimlik, tarif); {worlds} yerine satır satır yazılır.
    styles: seçilebilecek anlatım tarzları (kimlik, ad, yapı tarifi); {styles} satırları "kimlik: ad — tarif".
    {layouts}, {komur}, {fx}: izin verilen değerler layouts.py'den üretilir.
    """
    nn_str = f"{nn:02d}"
    prev_str = "\n".join(str(p) for p in previous) if isinstance(previous, list) else str(previous)
    worlds_str = "\n".join(f"{wid}: {desc}" for wid, desc in (worlds or []))
    styles_str = "\n".join(f"{sid}: {name} — {guide}" for sid, name, guide in (styles or []))
    return _fill_prompt(template, {
        "idea": str(idea), "nn": nn_str, "previous": prev_str,
        "worlds": worlds_str, "styles": styles_str,
        "layouts": _described(layouts.LAYOUTS, layouts.LAYOUT_DESC),
        "komur": _described(layouts.KOMUR, layouts.KOMUR_DESC),
        "fx": _described(layouts.FX, layouts.FX_DESC),
        "cliches": ", ".join(f"'{c}'" for c in check_scenes.CLICHES), "tones": _tones_str(),
    }, root=root)


def _fill_prompt(template: str, values: dict[str, str], root=None) -> str:
    """Substitute known placeholders once; JSON and user text stay literal."""
    context = {"storyguide": storytelling.training_context(),
               "brandguide": brand.training_context(root=root), "tags": _inline_tags_str(), **values}
    return re.sub(r'\{([a-z_]+)\}', lambda m: context.get(m[1], m[0]), template)


def _inline_tags_str() -> str:
    return ", ".join(f"[{t}]" for t in tones.INLINE_TAGS)


def _tones_str() -> str:
    return _described(tones.TONES, tones.TONE_DESC)


def _tokens(title: str) -> set[str]:
    """Başlıktaki içerik sözcükleri: Türkçe küçük harf, 2 harften kısa/eşit olanlar ve rakamlar atılır."""
    words = re.findall(r"\w+", check_scenes.turkish_lower(title or ""))
    return {w for w in words if len(w) > 2 and not w.isdigit()}


def similar_titles(title: str, previous_titles: list[str], threshold: float = 0.5) -> list[str]:
    """Önceki başlıklardan içerik sözcüklerinin Jaccard benzerliği >= threshold olanlar (konu tekrarı uyarısı)."""
    mine = _tokens(title)
    if not mine:
        return []
    out = []
    for old in previous_titles:
        theirs = _tokens(old)
        if theirs and len(mine & theirs) / len(mine | theirs) >= threshold:
            out.append(old)
    return out


def recent_titles(entries: list[tuple[str, str | None]], n: int = 10, exclude_nn: int | None = None) -> list[str]:
    """Son n videonun scenes.json başlıkları (title); başlığı olmayanlar atlanır."""
    return [t for t in recent_values(entries, "title", "", n, exclude_nn) if t]


def recent_values(entries: list[tuple[str, str | None]], key: str, default: str, n: int = 10,
                  exclude_nn: int | None = None, get=None) -> list[str]:
    """
    Son n videonun scenes.json kök alanı `key` değerleri (yeniden eskiye, tekrarsız). entries: (commit konusu,
    o committeki scenes.json). Yalnızca "Video NN:" commit'leri sayılır, her NN bir kez (en yenisi);
    alan yoksa ya da metin değilse default. exclude_nn: yeniden render edilen videonun kendi değeri yasaklanmasın.
    """
    seen_nn: set[int] = set()
    out: list[str] = []
    for subject, text in entries:
        m = re.match(r"\s*Video\s+(\d+)\s*:", subject or "")
        if not m:
            continue
        nn = int(m.group(1))
        if nn in seen_nn or nn == exclude_nn:
            continue
        seen_nn.add(nn)
        value = default
        if text:
            try:
                data = json.loads(text)
                value = (get(data) if get else data.get(key)) or default
            except Exception:
                pass
            if not isinstance(value, str):
                value = default
        if value not in out:
            out.append(value)
        if len(seen_nn) >= n:
            break
    return out


def recent_worlds(entries: list[tuple[str, str | None]], n: int = 10, exclude_nn: int | None = None) -> list[str]:
    """Son n videonun görsel dünyaları; world yoksa "gece"."""
    return recent_values(entries, "world", "gece", n, exclude_nn)


def recent_music_ids(entries: list[tuple[str, str | None]], n: int = 10, exclude_nn: int | None = None) -> list[str]:
    """Son n videoda kullanılan müzik parçası kimlikleri (scenes.json music.id); müziksizler atlanır."""
    ids = recent_values(entries, "music", "", n, exclude_nn,
                        get=lambda d: d["music"].get("id") if isinstance(d.get("music"), dict) else "")
    return [i for i in ids if i]


def recent_styles(entries: list[tuple[str, str | None]], n: int = 3, exclude_nn: int | None = None) -> list[str]:
    """Son n videonun anlatım tarzları; style yoksa "klasik"."""
    return recent_values(entries, "style", "klasik", n, exclude_nn)


def auditor_prompt(warnings: list[str], template: str, root=None) -> str:
    """
    Denetçi istemini yer tutucuları doldurarak oluşturur.
    """
    warn_str = "\n".join(str(w) for w in warnings) if isinstance(warnings, list) else str(warnings)
    return _fill_prompt(template, {"warnings": warn_str, "tones": ", ".join(tones.TONES)}, root=root)


def repair_prompt(errors: list[str], template: str, root=None) -> str:
    """
    Onarım istemini yer tutucuları doldurarak oluşturur.
    """
    err_str = "\n".join(str(e) for e in errors) if isinstance(errors, list) else str(errors)
    return _fill_prompt(template, {"errors": err_str, "tones": ", ".join(tones.TONES)}, root=root)
