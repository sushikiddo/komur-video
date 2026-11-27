import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build
import check_scenes
import narration


def test_optional_tones_and_effects_are_not_quality_errors():
    scenes = [{"id": str(i), "text": "Sade bir açıklama.", "visual": "none"} for i in range(6)]
    assert check_scenes.validate_tones(scenes) == ([], [])
    assert check_scenes.validate_variety(scenes) == ([], [])


def test_pronunciation_retains_punctuation_numbers_and_positional_counts():
    cfg = {"pronunciations": {"API": "ey pi ay", "Claude": "Klod"}}
    assert narration.spoken_word("API,", cfg) == "ey pi ay,"
    assert narration.spoken_word("5.6", cfg) == "beş nokta altı"
    assert narration.spoken_word("API'yi", cfg) == "API'yi"
    assert narration.spoken_text("[curious] Claude API, API.", cfg) == "[curious] Klod ey pi ay, ey pi ay."
    assert build.spoken_scenes({**cfg, "scenes": [{"text": "Claude API."}]}, True) == ["Klod ey pi ay."]


def test_delivery_validation_rejects_bad_input_before_network():
    cfg = {"max_pause": float("nan"), "voice_settings": {"stability": True},
           "pronunciations": {"iki kelime": "a", "API": "[laughs]"},
           "voice_take": "../../secret", "scenes": [{"id": "a", "text": "İki kelime.",
                                                      "emphasis": [0, 3], "pause_after": [True]}]}
    errors = narration.validate(cfg)
    assert len(errors) >= 6
    assert narration.validate({"scenes": [{"text": "İki kelime.", "emphasis": [2], "pause_after": [1]}]}) == []


def test_editorial_warnings_are_not_a_naturalness_score():
    cfg = {"scenes": [{"id": "a", "text": "İşte o zaman anladım. Ben denedim."},
                      {"id": "b", "text": "İşte o zaman anladım. Farklı bir açıklama."}]}
    warnings = narration.editorial_warnings(cfg)
    assert any("tekrar" in w.lower() for w in warnings)
    assert any("deneyim" in w.lower() for w in warnings)


def test_repeated_opening_and_closing_against_previous_scripts():
    cfg = {"scenes": [{"text": "Bir rokete bindin. Dümdüz uçuyorsun."}, {"text": "Kömür'ü takip et."}]}
    assert any("açılış" in w for w in narration.editorial_warnings(cfg, [cfg]))
    assert any("kapanış" in w for w in narration.editorial_warnings(cfg, [cfg]))
