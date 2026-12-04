"""Optional editorial metadata and hook selection; no model/audio/network calls."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import re

import narration


SERIES = {
    "deniyor": {
        "name": "Kömür deniyor",
        "guide": "Tek bir işlem, önce tahmin sonra gözlenebilir kanıt. Kayıt yoksa somut eylemi canlandır; deney yapıldı deme, kaynak bilgisini açıklamada tut.",
    },
    "dogru-sanilan": {
        "name": "Doğru sanılan",
        "guide": "Somut bir yaygın varsayım kur, sınırını kanıtla göster, işe yarayan daha dar kuralı ver.",
    },
    "bir-soru": {
        "name": "Bir soru, bir cevap",
        "guide": "Tek somut soruda tahmin yaptır, mekanizmayı görünür kıl ve açılıştaki soruyu cevapla.",
    },
    "nerede-hata": {
        "name": "Nerede hata?",
        "guide": "Belirli bir hata anını göster, olası nedeni sorgulat, neden ve düzeltmeyi aynı örnekte bağla.",
    },
    "perde-arkasi": {
        "name": "Perde arkası",
        "guide": "Görünür sonucun arkasındaki gizli kuralı, mühendislik kararını veya doğa/sistem mekanizmasını adım adım aç.",
    },
    "tek-karar": {
        "name": "Tek karar",
        "guide": "Gerçek bir olayda tek bir kritik seçimi veya kırılma anını, o anın kısıtları ve doğrulanmış sonucuyla anlat.",
    },
    "gorunmeyen-ayrinti": {
        "name": "Gözden kaçan",
        "guide": "Herkesin baktığı ama fark etmediği küçük bir nesne, iz veya tasarım detayından yola çıkıp büyük hikâyeyi aç.",
    },
}
BEATS = ("hook", "question", "tension", "proof", "reveal", "payoff", "callback")
MECHANISMS = {
    "zihin-okuma": "Zihin okuma",
    "ortak-dusman": "Ortak düşman",
    "odunc-kanit": "Ödünç kanıt",
    "isimli-vaat": "İsimli vaat",
    "ters-hukum": "Ters hüküm",
    "merak-boslugu": "Merak boşluğu",
    "etiketleme": "Etiketleme",
    "hikaye-girisi": "Hikâye girişi",
    "cerceve": "Çerçeve",
    "bedel": "Bedel",
}
_PROMPTS = Path(__file__).resolve().parent / "app" / "prompts"


def _text(value, limit):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def validate(cfg):
    """Return (schema errors, editorial warnings); absent metadata stays valid.

    narration.validate owns ordinary scene speech, support/blocking own their
    visual schema. Hook speech uses the same displayed-word tokenizer.
    """
    if not isinstance(cfg, dict):
        return [], []  # The root validator owns non-object drafts.
    errors, warnings = [], []

    def error(message):
        errors.append("HATA: [hikâye] " + message)

    def warn(message):
        warnings.append("UYARI: [hikâye] " + message)

    scenes = cfg.get("scenes", [])
    scene_list = scenes if isinstance(scenes, list) else []
    valid_scenes = [scene for scene in scene_list if isinstance(scene, dict)]
    has_story = "story" in cfg
    story = cfg.get("story")
    if has_story:
        if not isinstance(story, dict):
            error("story bir nesne olmalı.")
        else:
            series = story.get("series")
            if not isinstance(series, str) or series not in SERIES:
                error("story.series geçerli bir seri kimliği olmalı: " + ", ".join(SERIES) + ".")
            for field in ("takeaway", "promise"):
                if not _text(story.get(field), 240):
                    error(f"story.{field} 1–240 karakterlik dolu bir metin olmalı.")
            payoff = story.get("payoff_scene")
            if not _text(payoff, 80) or not any(s.get("id") == payoff for s in valid_scenes):
                error("story.payoff_scene mevcut bir sahne id'si olmalı (1–80 karakter).")
        if not scene_list or len(valid_scenes) != len(scene_list):
            error("story için boş olmayan, geçerli sahneler listesi gerekli.")
        if valid_scenes and valid_scenes[0].get("beat") != "hook":
            error("İlk sahnenin beat alanı hook olmalı.")
        if valid_scenes and valid_scenes[-1].get("beat") not in ("payoff", "callback"):
            error("Son sahnenin beat alanı payoff veya callback olmalı.")

    for scene in valid_scenes:
        if has_story or "beat" in scene:
            beat = scene.get("beat")
            if not isinstance(beat, str) or beat not in BEATS:
                error(f"{scene.get('id', '?')}: beat şu değerlerden biri olmalı: {', '.join(BEATS)}.")

    if "hooks" in cfg:
        hooks = cfg["hooks"]
        if not isinstance(hooks, list) or not 2 <= len(hooks) <= 3:
            error("hooks 2–3 açılış alternatifi içeren bir liste olmalı.")
        if isinstance(hooks, list):
            seen_mechanisms = []
            for i, hook in enumerate(hooks):
                if not isinstance(hook, dict):
                    error(f"hooks[{i}] label, text ve head içeren bir nesne olmalı.")
                    continue
                if not _text(hook.get("label"), 60):
                    error(f"hooks[{i}].label 1–60 karakterlik dolu bir metin olmalı.")
                if "mechanism" in hook:
                    mechanism = hook.get("mechanism")
                    if not isinstance(mechanism, str) or mechanism not in MECHANISMS:
                        error(f"hooks[{i}].mechanism şu değerlerden biri olmalı: {', '.join(MECHANISMS)}.")
                    else:
                        seen_mechanisms.append(mechanism)
                text = hook.get("text")
                if not _text(text, 1000):
                    error(f"hooks[{i}].text 1–1000 karakterlik dolu bir konuşma olmalı.")
                else:
                    words = narration.words(text)
                    if not words or any(not re.search(r"\w", word) for word in words):
                        error(f"hooks[{i}].text görünür kelimeler içermeli; tek başına noktalama işaretini kelimeye bitiştir.")
                head = hook.get("head")
                if not isinstance(head, list) or len(head) != 2 or not all(_text(line, 50) for line in head):
                    error(f"hooks[{i}].head 1–50 karakterlik iki dolu metin satırı olmalı.")
            warned_mechanisms = set()
            for mechanism in seen_mechanisms:
                if seen_mechanisms.count(mechanism) >= 2 and mechanism not in warned_mechanisms:
                    warned_mechanisms.add(mechanism)
                    warn(f"Açılış alternatifleri aynı mekanizmayı kullanıyor: {MECHANISMS[mechanism]}; farklı mekanizmalar dene.")
        index = cfg.get("hook_index", 0)
        if type(index) is not int or not isinstance(hooks, list) or not 0 <= index < len(hooks):
            error("hook_index hooks listesindeki 0 tabanlı tam sayı olmalı.")
    elif "hook_index" in cfg:
        error("hook_index kullanmak için hooks listesi gerekli.")

    if has_story and valid_scenes:
        beats = [scene.get("beat") for scene in valid_scenes]
        if not any(beat in ("question", "tension") for beat in beats):
            warn("Tahmin/soru veya gerilim anını kontrol et; açılışın cevabı neden beklensin?")
        if not any(beat in ("proof", "reveal") for beat in beats):
            warn("Açılış vaadini taşıyan açıklayıcı kanıt/model sahnesi görünmüyor.")
        for scene in valid_scenes:
            if scene.get("beat") in ("proof", "reveal") and not any(scene.get(field) for field in ("support", "visual_plan", "stage")):
                warn(f"{scene.get('id', '?')}: kanıt/açıklamayı ilgili yerel görüntü veya somut eylem canlandırmasıyla desteklemeyi kontrol et.")
    return errors, warnings


def choose_hook(cfg, index):
    """Select an alternative without mutating the draft or reusing stale speech.

    Existing visual anchors are bounded to the new first-scene word count. Their
    semantic placement can then be reviewed in the editor; other scenes stay intact.
    """
    if not isinstance(cfg, dict):
        raise ValueError("Taslak bir nesne olmalı.")
    errors, _ = validate(cfg)
    if errors:
        raise ValueError("\n".join(errors))
    hooks, scenes = cfg.get("hooks"), cfg.get("scenes")
    if (not isinstance(hooks, list) or type(index) is not int or not 0 <= index < len(hooks)
            or not isinstance(scenes, list) or not scenes or not isinstance(scenes[0], dict)):
        raise ValueError("Geçerli bir açılış alternatifi ve ilk sahne gerekli.")
    result = deepcopy(cfg)
    hook, first = result["hooks"][index], result["scenes"][0]
    first["text"] = first["say"] = hook["text"]
    first["head"] = deepcopy(hook["head"])
    first.pop("emphasis", None)
    first.pop("pause_after", None)
    word_count = len(narration.words(hook["text"]))
    for support in (first.get('support'),first.get('stage'),first.get('visual_plan')):
        if isinstance(support, dict):
            for field in ("at_word", "reveal_word"):
                if type(support.get(field)) is int:
                    support[field] = max(1, min(word_count, support[field]))
    support, plan = first.get('support'), first.get('visual_plan')
    for art in (support.get('art') if isinstance(support, dict) else None,
                plan.get('animation') if isinstance(plan, dict) else None):
        if not isinstance(art, dict) or not isinstance(art.get('layers'), list):
            continue
        for layer in art['layers']:
            if isinstance(layer, dict) and type(layer.get('at_word')) is int:
                layer['at_word'] = max(1, min(word_count, layer['at_word']))
    result["hook_index"] = index
    result.pop("voice_take", None)
    return result


def training_context():
    """Read persistent project guidance and examples for every model operation."""
    guide = (_PROMPTS / "story-guide.md").read_text(encoding="utf-8").strip()
    examples = json.loads((_PROMPTS / "story-examples.json").read_text(encoding="utf-8"))
    return guide + "\n\nİyi/kötü örnekler (kopyalanacak senaryo değil, editörlük örneği):\n" + json.dumps(examples, ensure_ascii=False, indent=2)
