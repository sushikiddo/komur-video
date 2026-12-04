"""Editorial schema, hook selection and persistent training-context contracts."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def module():
    # An assertion makes the first red run describe the missing feature clearly.
    assert (Path(__file__).resolve().parent.parent / "storytelling.py").is_file(), "storytelling module is missing"
    import storytelling
    return storytelling


def draft():
    return {
        "story": {"series": "bir-soru", "takeaway": "Bağlamı gereken anda ver.",
                  "promise": "Açık dosyanın neden yetmediğini göster.", "payoff_scene": "end"},
        "hooks": [
            {"label": "Olay", "text": "Dosya açık ama cevap yanlış.", "head": ["DOSYA AÇIK", "CEVAP YANLIŞ"]},
            {"label": "Soru", "text": "[curious] Dosya nerede?", "head": ["DOSYA", "NEREDE?"]},
            {"label": "Tahmin", "text": "Bu dosyayı gerçekten gördü mü?", "head": ["GERÇEKTEN", "GÖRDÜ MÜ?"]},
        ],
        "hook_index": 0,
        "voice_take": "a" * 32,
        "scenes": [
            {"id": "hook", "beat": "hook", "text": "Dosya açık ama cevap yanlış.",
             "say": "Dosya açık ama cevap yanlış.", "head": ["DOSYA AÇIK", "CEVAP YANLIŞ"],
             "emphasis": [4], "pause_after": [5], "blocking": "sor",
             "support": {"kind": "diagram", "model": "boundary", "alt": "Dosya bağlamın dışında.",
                         "labels": ["DOSYA", "BAĞLAM"], "at_word": 4, "reveal_word": 5}},
            {"id": "guess", "beat": "question", "text": "Açık olması yeter mi?", "say": "Açık olması yeter mi?"},
            {"id": "proof", "beat": "proof", "text": "Sınırın dışındaki dosya cevaba girmez.",
             "say": "Sınırın dışındaki dosya cevaba girmez.",
             "support": {"kind": "diagram", "model": "boundary", "alt": "Dosya ve bağlam sınırı."}},
            {"id": "end", "beat": "callback", "text": "Dosya açık. Şimdi bağlama da girdi.",
             "say": "Dosya açık. Şimdi bağlama da girdi."},
        ],
    }


def test_old_drafts_and_complete_editorial_metadata_are_valid():
    story = module()
    assert story.validate({"scenes": [{"id": "a", "text": "Eski bir taslak."}]}) == ([], [])
    assert story.validate(draft()) == ([], [])


@pytest.mark.parametrize("field,value", [
    ("series", []), ("series", "unknown"), ("takeaway", ""), ("takeaway", "a" * 241),
    ("promise", 4), ("payoff_scene", "missing"),
])
def test_story_rejects_invalid_identity_promise_and_payoff(field, value):
    cfg = draft()
    cfg["story"][field] = value
    errors, _ = module().validate(cfg)
    assert errors and any(field in error for error in errors)


@pytest.mark.parametrize("story", [None, [], "bir-soru", {}])
def test_present_story_must_be_a_complete_object(story):
    cfg = draft()
    cfg["story"] = story
    assert module().validate(cfg)[0]


@pytest.mark.parametrize("hooks", [None, {}, [], [{}], [{}, {}, {}, {}], [None, None]])
def test_hooks_require_two_or_three_complete_alternatives(hooks):
    cfg = draft()
    cfg["hooks"] = hooks
    assert module().validate(cfg)[0]


@pytest.mark.parametrize("field,value", [
    ("label", ""), ("label", "a" * 61), ("text", ""), ("text", "a" * 1001),
    ("text", "Bir — soru."), ("text", "[curious]"),
    ("head", "İKİ SATIR"), ("head", ["TEK"]), ("head", ["A", ""]),
    ("head", ["A", 4]), ("head", ["a" * 51, "B"]),
])
def test_hook_payload_rejects_unusable_display_or_speech(field, value):
    cfg = draft()
    cfg["hooks"][1][field] = value
    assert module().validate(cfg)[0]


@pytest.mark.parametrize("index", [True, -1, 3, 0.0, "1", None])
def test_hook_index_has_strict_integer_bounds(index):
    cfg = draft()
    cfg["hook_index"] = index
    assert module().validate(cfg)[0]
    with pytest.raises(ValueError):
        module().choose_hook(draft(), index)


def test_index_without_hooks_is_rejected():
    assert module().validate({"scenes": [], "hook_index": 0})[0]


@pytest.mark.parametrize("position,beat", [(0, "question"), (-1, "tension"), (1, []), (1, "invented")])
def test_story_beats_enforce_a_hook_and_resolved_ending(position, beat):
    cfg = draft()
    cfg["scenes"][position]["beat"] = beat
    assert module().validate(cfg)[0]


def test_story_requires_scenes_and_explicit_beats():
    cfg = draft()
    cfg["scenes"] = []
    assert module().validate(cfg)[0]
    cfg = draft()
    cfg["scenes"][1].pop("beat")
    assert module().validate(cfg)[0]


def test_choose_hook_is_deep_copy_and_invalidates_only_changed_speech_state():
    cfg = draft()
    original = copy.deepcopy(cfg)
    chosen = module().choose_hook(cfg, 1)
    assert cfg == original
    assert chosen["hook_index"] == 1
    assert chosen["scenes"][0]["text"] == chosen["scenes"][0]["say"] == "[curious] Dosya nerede?"
    assert chosen["scenes"][0]["head"] == ["DOSYA", "NEREDE?"]
    assert not chosen["scenes"][0].get("emphasis")
    assert not chosen["scenes"][0].get("pause_after")
    assert "voice_take" not in chosen
    assert chosen["scenes"][1:] == cfg["scenes"][1:]
    support = chosen["scenes"][0]["support"]
    assert support == {**cfg["scenes"][0]["support"], "at_word": 2, "reveal_word": 2}
    assert chosen["scenes"][0]["blocking"] == "sor"
    chosen["scenes"][0]["head"][0] = "DEĞİŞTİ"
    chosen["scenes"][0]["support"]["labels"].append("YENİ")
    assert cfg == original


def test_choose_hook_preserves_valid_anchors_and_legacy_draft_fields():
    cfg = draft()
    cfg.pop("story")
    cfg["scenes"][0]["support"]["at_word"] = 1
    cfg["scenes"][0]["support"].pop("reveal_word")
    cfg["pronunciations"] = {"API": "ey pi ay"}
    chosen = module().choose_hook(cfg, 2)
    assert chosen["scenes"][0]["support"]["at_word"] == 1
    assert "reveal_word" not in chosen["scenes"][0]["support"]
    assert chosen["pronunciations"] == {"API": "ey pi ay"}


def test_choose_short_hook_bounds_automatic_and_resolved_animation_word_anchors():
    cfg = draft()
    cfg['scenes'][0]['visual_plan'] = {'at_word': 1, 'reveal_word': 5,
                                     'animation': {'layers': [{'at_word': 5}, {'appear': .5}]}}
    cfg['scenes'][0]['support']['art'] = {'layers': [{'at_word': 4}, {'at_word': 1}]}
    original = copy.deepcopy(cfg)
    chosen = module().choose_hook(cfg, 1)
    assert chosen['scenes'][0]['visual_plan']['animation']['layers'] == [{'at_word': 2}, {'appear': .5}]
    assert chosen['scenes'][0]['visual_plan']['at_word'] == 1
    assert chosen['scenes'][0]['visual_plan']['reveal_word'] == 2
    assert chosen['scenes'][0]['support']['art']['layers'] == [{'at_word': 2}, {'at_word': 1}]
    assert cfg == original


@pytest.mark.parametrize("changes", [{"scenes": []}, {"hooks": []}])
def test_choose_hook_rejects_an_unusable_draft(changes):
    with pytest.raises(ValueError):
        module().choose_hook({**draft(), **changes}, 0)


def test_editorial_warnings_describe_missing_evidence_without_quality_scores():
    cfg = draft()
    cfg["scenes"][2].pop("support")
    errors, warnings = module().validate(cfg)
    assert errors == []
    assert any("kanıt" in warning.lower() or "görsel" in warning.lower() for warning in warnings)
    assert all("puan" not in warning.lower() and "%" not in warning for warning in warnings)


@pytest.mark.parametrize('visual', ['visual_plan', 'stage'])
def test_story_does_not_report_a_planned_concrete_shot_as_missing_support(visual):
    cfg = draft()
    cfg['scenes'][2].pop('support')
    # Their own validators own the visual schemas; story only knows the support exists.
    cfg['scenes'][2][visual] = {'planned': True}
    assert module().validate(cfg) == ([], [])


def test_training_context_loads_project_guide_and_machine_readable_examples():
    story = module()
    context = story.training_context()
    examples_path = Path(story.__file__).parent / "app/prompts/story-examples.json"
    examples = json.loads(examples_path.read_text(encoding="utf-8"))
    assert isinstance(examples, list) and len(examples) >= 3
    for example in examples:
        assert example["bad"] and example["why"] and example["good"]
        # The consumer receives every example, rather than an unused guide path.
        assert example["bad"] in context and example["good"] in context
    assert len(context) > 3000
    for sid, series in story.SERIES.items():
        assert sid in context and series["name"] and series["guide"]


def test_hook_mechanism_validation_and_duplicate_warning():
    story = module()
    assert len(story.MECHANISMS) == 10

    # Mechanism'siz eski taslak geçerli kalır.
    legacy = draft()
    assert story.validate(legacy) == ([], [])

    # Üç farklı geçerli mekanizma hatasız ve uyarısız geçer.
    distinct = draft()
    for hook, mech in zip(distinct["hooks"], ("ters-hukum", "merak-boslugu", "bedel")):
        hook["mechanism"] = mech
    assert story.validate(distinct) == ([], [])

    # Bilinmeyen veya geçersiz mekanizma hata verir.
    for bad in ("uydurma", "", None, 123):
        invalid = draft()
        invalid["hooks"][1]["mechanism"] = bad
        errors, _ = story.validate(invalid)
        assert any("hooks[1].mechanism" in err for err in errors)

    # Aynı mekanizma iki hook'ta kullanılırsa hata değil uyarı üretir.
    dup = draft()
    dup["hooks"][0]["mechanism"] = "ters-hukum"
    dup["hooks"][1]["mechanism"] = "ters-hukum"
    dup["hooks"][2]["mechanism"] = "bedel"
    errors, warnings = story.validate(dup)
    assert errors == []
    assert any("Ters hüküm" in w and "aynı mekanizmayı" in w for w in warnings)
