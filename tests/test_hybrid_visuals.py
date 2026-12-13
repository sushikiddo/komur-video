import copy

import pytest

import visuals


BIBLE = 'KÖMÜR HİBRİT: A woman in a rust coat at a blue bus stop.'
SHOT = 'Kömür nudges the umbrella toward the woman.'


def test_hybrid_is_explicit_and_has_its_own_visual_language():
    assert visuals.is_hybrid({'visual_bible': BIBLE})
    assert not visuals.is_hybrid({'visual_bible': 'Shot in ' + BIBLE})
    assert not visuals.is_hybrid({})
    assert visuals.key_for(SHOT, BIBLE) != visuals.key_for(SHOT)
    assert visuals.key_for(SHOT, BIBLE) != visuals.key_for(SHOT, BIBLE.replace('blue', 'green'))
    assert 'photorealistic' in visuals.full_prompt(SHOT, 'Autumn light')


@pytest.mark.parametrize('provider', [visuals.generate, visuals.generate_chatgpt])
def test_hybrid_provider_request(tmp_path, monkeypatch, provider):
    def run(args, **kwargs):
        request = next(a for a in args if 'SCENE DATA:' in a)
        assert 'photorealistic' not in request
        assert 'Only if the shot asks' in request
        assert 'yellow-green eyes' in request and 'navy headband' in request
        assert 'rust coat' in request and 'umbrella' in request
        raise RuntimeError('request checked')

    monkeypatch.setattr(visuals.shutil, 'which', lambda name: name)
    monkeypatch.setattr(visuals.subprocess, 'run', run)
    with pytest.raises(RuntimeError, match='request checked'):
        provider(tmp_path, SHOT, bible=BIBLE)


@pytest.mark.parametrize('fallback', [False, True])
def test_hybrid_drops_legacy_photos_skips_archive_and_rehearses_from_cache(tmp_path, monkeypatch, fallback):
    folder = tmp_path / 'assets/support'
    folder.mkdir(parents=True)
    (folder / 'old.png').write_bytes(b'old photo')
    cfg = {'visual_bible': BIBLE, 'scenes': [{
        'id': 's1', 'layout': 'sinema', 'visual': 'none', 'text': 'Otobüs geldi.',
        'visual_plan': {'mode': 'realistic', 'archive': 'blue bus stop', 'prompt': SHOT},
        'support': {'kind': 'image', 'src': 'assets/support/old.png', 'generation_key': visuals.key_for(SHOT)},
    }]}

    def draw(root, prompt, *, bible):
        assert bible == BIBLE and prompt == SHOT
        return b'\x89PNG\r\n\x1a\nnew'

    def store(root, name, data, metadata):
        assert metadata['credit'] == credit
        (folder / 'new.png').write_bytes(data)
        return 'assets/support/new.png'

    credit = visuals.CHATGPT_CREDIT if fallback else visuals.HYBRID_CREDIT
    monkeypatch.setattr(visuals, '_fetch_archive', lambda *_: pytest.fail('archive lookup'))
    monkeypatch.setattr(visuals, '_chatgpt_fallback_enabled', lambda: fallback)
    monkeypatch.setattr(visuals, 'quota_block', lambda root: 'blocked' if fallback else None)
    monkeypatch.setattr(visuals, 'generate_chatgpt' if fallback else 'generate', draw)
    monkeypatch.setattr(visuals.media_store, 'import_media', store)
    rehearsal = copy.deepcopy(cfg)
    assert visuals.preview(rehearsal, tmp_path) == ['s1']
    assert 'support' not in rehearsal['scenes'][0]
    assert visuals.prepare(tmp_path, cfg) == []
    support = cfg['scenes'][0]['support']
    assert support['credit'] == credit and support['src'] == 'assets/support/new.png'
    assert visuals.preview(rehearsal, tmp_path) == []
    assert rehearsal['scenes'][0]['support'] == support


def test_pilot_uses_the_illustrated_cover_and_flags_missing_shots():
    import json
    from pathlib import Path

    import cover
    import editorial

    pilot = Path(__file__).resolve().parents[1] / "examples" / "annem-nerede.json"
    cfg = json.loads(pilot.read_text(encoding="utf8"))
    assert visuals.required_plans(cfg) == []
    source = cover.build_cover_html(cfg)
    assert "assets/support/annem-nerede.png" in source
    assert 'id="komur"' not in source
    notes = editorial.review(cfg)["notes"]
    assert {n["scene"] for n in notes if n["kind"] == "hybrid_frames"} == {
        "search", "paw", "glass", "payoff", "cta"
    }
    first = cfg["scenes"][0]
    first["text"] = "Elif " * 13 + "durdu."
    assert any(n["kind"] == "hybrid_opening" for n in editorial.review(cfg)["notes"])
    first["komur"] = "kose"
    first["visual_plan"]["archive"] = "photo"
    assert len(visuals.required_plans(cfg)) == 2
