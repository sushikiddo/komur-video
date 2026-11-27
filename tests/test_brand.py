from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import core


def test_brand_recommends_existing_worlds_without_banning_recent_ones():
    import brand
    import worlds
    assert brand.recommended_worlds() == ['gece', 'atolye', 'muze']
    assert all(w in worlds.WORLDS for w in brand.recommended_worlds())
    summary = brand.summary()
    assert summary['recommended_worlds'] == brand.recommended_worlds()
    summary['recommended_worlds'].clear()
    assert len(brand.recommended_worlds()) == 3
    assert 'yasak' in brand.training_context()


def test_all_model_steps_receive_brand_director_examples_and_stage_schema():
    root = Path(__file__).resolve().parent.parent / 'app/prompts'
    texts = [core.writer_prompt('Bir dosya', 14, [], (root/'writer.txt').read_text(encoding='utf-8'),
                                worlds=[('gece', 'son kullanıldı; önerilen')]),
             core.auditor_prompt([], (root/'auditor.txt').read_text(encoding='utf-8')),
             core.repair_prompt([], (root/'repair.txt').read_text(encoding='utf-8'))]
    for text in texts:
        for placeholder in ('storyguide', 'brandguide', 'directionguide', 'worlds', 'warnings', 'errors'):
            assert '{' + placeholder + '}' not in text
        assert 'Kanal kimliği' in text
        assert 'Kısa yönetmen rehberi' in text
        assert 'stage' in text and 'reveal_word' in text
        assert 'inspect' in text and 'workshop' in text
        assert '`visual: "none"`' in text
        assert 'layout/komur' in text
        assert 'İyi/kötü örnekler' in text
        assert 'gece' in text and 'atolye' in text and 'muze' in text
    assert 'son videolarda kullanılanlar listede yok' not in texts[0]
    assert 'Her sahneye "bg" alanı da yaz' not in texts[0]
    assert 'eksikse ya da soyutsa' not in texts[1]
    assert 'son kullanıldı; önerilen' in texts[0]


def test_prompt_renderer_does_not_rewrite_placeholder_like_user_input():
    assert '{nn}' in core.writer_prompt('Dosyadaki {nn} değerini anlat.', 14, [], '{idea}')


def test_stage_changes_appear_in_scene_diff():
    before = {'scenes': [{'id': 's', 'stage': {'action': 'inspect'}}]}
    after = {'scenes': [{'id': 's', 'stage': {'action': 'resolve'}}]}
    assert any(d['field'] == 'stage' for d in core.diff_scenes(before, after))
