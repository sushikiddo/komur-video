"""Second cinema image: cache, graceful fallback, cuts and sentence advice."""
import base64
import copy
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_scenes
import layouts
import narration
import production
import scene_art
import supporting
import visuals

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+afo0AAAAASUVORK5CYII=')
FIRST = 'Dağın kraterinden yükselen kül bulutu.'
SECOND = 'Aynı kül bulutu şimdi dağın yamacına ulaşıyor.'


def planned(layout='sinema'):
    return {'visual_bible': 'Soğuk ışık, aynı dağ.', 'scenes': [{
        'id': 'turn', 'layout': layout, 'head': ['KÜL', 'YAKLAŞIYOR'],
        'text': 'Kül yamaca ulaştı.', 'visual': 'none',
        'visual_plan': {'mode': 'realistic', 'prompt': FIRST, 'second_prompt': SECOND,
                        'animation': {'background': '#dce8ec', 'layers': [
                            {'name': 'Dağ', 'paths': [{'d': 'M0 600L470 100L940 600Z',
                                                     'fill': '#435d6b'}]}]}}}]}


@pytest.fixture
def image_service(monkeypatch):
    monkeypatch.setenv('KOMUR_IMAGE_FALLBACK', 'off')
    calls = []

    def generate(root, prompt, *, bible=''):
        calls.append((prompt, bible))
        return PNG if prompt == FIRST else PNG + b'second'

    monkeypatch.setattr(visuals, 'generate', generate)
    # Only ffprobe is faked; import, digest and manifest writes stay real.
    monkeypatch.setattr(visuals.media_store.subprocess, 'run', lambda *a, **kw:
                        SimpleNamespace(returncode=0, stdout=json.dumps({
                            'streams': [{'codec_type': 'video', 'codec_name': 'png'}]})))
    return calls


def test_second_image_uses_same_key_manifest_and_cache(tmp_path, image_service):
    cfg = planned()
    assert visuals.prepare(tmp_path, cfg) == []
    support = cfg['scenes'][0]['support']
    assert 'second_src' in support
    assert support['src'] != support['second_src']
    assert (tmp_path / support['second_src']).read_bytes() == PNG + b'second'
    for prompt, field in [(FIRST, 'src'), (SECOND, 'second_src')]:
        key = visuals.key_for(prompt, cfg['visual_bible'])
        saved = json.loads((tmp_path / '.studio/visual-cache' / (key + '.json')).read_text())
        assert saved == {'src': support[field], 'sha256': production.digest(tmp_path / support[field]), 'credit': visuals.CREDIT}
    again = planned()
    visuals.prepare(tmp_path, again)
    assert again['scenes'][0]['support'] == support
    assert image_service == [(FIRST, cfg['visual_bible']), (SECOND, cfg['visual_bible'])]


@pytest.mark.parametrize('error', [visuals.ImageQuotaError('kota doldu'), ValueError('servis yok')])
def test_second_failure_keeps_first_image_and_logs_reason(tmp_path, monkeypatch, image_service, error):
    generate = visuals.generate

    def fail_second(root, prompt, **kwargs):
        if prompt == SECOND:
            raise error
        return generate(root, prompt, **kwargs)

    monkeypatch.setattr(visuals, 'generate', fail_second)
    logs = []
    cfg = planned()
    assert visuals.prepare(tmp_path, cfg, logs.append) == []
    support = cfg['scenes'][0]['support']
    assert support['kind'] == 'image' and 'second_src' not in support
    assert any(visuals._failure_note(error) in line for line in logs)
    key = visuals.key_for(SECOND, cfg['visual_bible'])
    assert 'failed_at' in json.loads((tmp_path / '.studio/visual-cache' / (key + '.json')).read_text())
    monkeypatch.setattr(visuals, 'generate', lambda *a, **kw: pytest.fail('failure cooldown'))
    visuals.prepare(tmp_path, planned())


def test_main_failure_never_attempts_second(tmp_path, monkeypatch):
    monkeypatch.setenv('KOMUR_IMAGE_FALLBACK', 'off')
    calls = []

    def fail(root, prompt, **kwargs):
        calls.append(prompt)
        raise visuals.ImageQuotaError('kota doldu')

    monkeypatch.setattr(visuals, 'generate', fail)
    cfg = planned()
    assert visuals.prepare(tmp_path, cfg)
    assert calls == [FIRST]
    assert 'support' not in cfg['scenes'][0]


@pytest.mark.parametrize('layout,mode', [('kart', 'realistic'), ('sinema', 'animation')])
def test_second_is_only_generated_for_realistic_cinema(tmp_path, image_service, layout, mode):
    cfg = planned(layout)
    cfg['scenes'][0]['visual_plan']['mode'] = mode
    visuals.prepare(tmp_path, cfg)
    support = cfg['scenes'][0].get('support')
    assert 'second_src' not in (support or {})
    assert all(prompt != SECOND for prompt, _ in image_service)
    if mode == 'realistic':
        assert support and support['kind'] == 'image'
    else:
        assert support is None


@pytest.mark.parametrize('count', [5, 16, 17])
@pytest.mark.parametrize('tag', ['', '[excited] '])
def test_sentence_word_limit_is_advice_and_ignores_tone_tags(count, tag):
    text = tag + ' '.join(['kelime'] * count) + '.'
    assert len(narration.words(text)) == count
    errors, warnings = check_scenes.validate_scenes([{'id': 'turn', 'head': ['KÜL'], 'text': text}])
    assert errors == []
    long = [w for w in warnings if 'UYARI: [turn] cümle çok uzun' in w]
    assert bool(long) == (count > 16)


@pytest.mark.parametrize('separator', ['. ', '! ', '? ', '… '])
def test_sentence_limit_counts_each_sentence_separately(separator):
    text = separator.join([' '.join(['kelime'] * 16)] * 2)
    assert check_scenes.validate_scenes([{'id': 'turn', 'head': ['KÜL'], 'text': text}]) == ([], [])


def cinema():
    return {'id': 'turn', 'layout': 'sinema', 'start': 3, 'dur': 7, 'speech': 7,
            'support': {'kind': 'image', 'src': 'assets/first.png', 'alt': 'Kül'}}


@pytest.mark.parametrize('shots,cut', [(None, 4.6667), ([], 3.5),
    ([{'at': 0, 'x': 50, 'y': 50, 'scale': 1.2},
      {'at': 4, 'x': 50, 'y': 50, 'scale': 1.2}], 4)])
def test_second_markup_and_hard_cut_share_layout_time(shots, cut):
    s = cinema()
    s['support']['second_src'] = 'assets/second.png'
    if shots is not None:
        s['support']['shots'] = shots
    assert layouts.second_cut(s) == cut
    assert '<img class="support-media support-second" src="assets/second.png" alt="">' in supporting.markup(s)
    js = supporting.animation(s)
    assert 'tl.set("#sc-turn .support .support-second", {opacity: 0}, 3.0000);' in js
    assert f'tl.set("#sc-turn .support .support-second", {{opacity: 1}}, {3 + cut:.4f});' in js


def test_no_second_source_keeps_legacy_output_byte_identical():
    s = cinema()
    s['support']['shots'] = []
    assert layouts.second_cut(s) is None
    assert supporting.markup(s) == ('<div class="support support-scene support-cinema" role="img" '
        'aria-label="Kül"><div class="support-frame"><img class="support-media" '
        'src="assets/first.png" alt="Kül"></div></div>')
    assert supporting.animation(s) == 'tl.set("#sc-turn .support", {opacity: 1}, 3.000);'
    # Golden captured from HEAD:supporting.py, including automatic camera shots.
    s['support'].pop('shots')
    output = supporting.markup(s) + '\n' + supporting.animation(s)
    assert hashlib.sha256(output.encode()).hexdigest() == 'a7f8ba06fe86a6e9cc449591e620c727526254ea824d54c23c7c275eea396748'


@pytest.mark.parametrize('value', [None, '', 'short', 'x' * 1601])
def test_second_prompt_validation_is_preserved(value):
    plan = planned()['scenes'][0]['visual_plan']
    assert scene_art.validate_plan(plan) == []
    plan['second_prompt'] = value
    assert any('second_prompt' in e for e in scene_art.validate_plan(plan))


def test_second_cinema_scope_and_video_budget_validation_are_preserved():
    s = planned()['scenes'][0]
    assert check_scenes.validate_cinema([s]) == []
    other = copy.deepcopy(s)
    other['id'] = 'other'
    assert any('en çok 1' in e for e in check_scenes.validate_cinema([s, other]))
    other['layout'] = 'kart'
    other['support'] = {'second_src': 'assets/second.png'}
    errors = check_scenes.validate_cinema([other])
    assert any('second_prompt yalnız sinema' in e for e in errors)
    assert any('second_src yalnız sinema' in e for e in errors)



def test_second_image_skipped_after_quota_error(tmp_path, image_service, monkeypatch):
    cfg = planned()
    other = json.loads(json.dumps(cfg['scenes'][0]))
    other.update(id='other', layout='sinema')
    other['visual_plan'] = {k: v for k, v in other['visual_plan'].items() if k != 'second_prompt'}
    other['visual_plan']['prompt'] = 'Köydeki çatılara kül yağıyor.'
    cfg['scenes'].append(other)
    calls = []

    def generate(root, prompt, *, bible=''):
        calls.append(prompt)
        if prompt == FIRST:
            return PNG
        raise visuals.ImageQuotaError('Gemini görsel kotası doldu')

    monkeypatch.setattr(visuals, 'generate', generate)
    visuals.prepare(tmp_path, cfg)
    assert FIRST in calls and SECOND not in calls
    assert 'second_src' not in cfg['scenes'][0]['support']


def test_non_cinema_realistic_scenes_also_generate_images(tmp_path, image_service):
    cfg = planned(layout='kart')
    cfg['scenes'][0]['visual_plan'].pop('second_prompt')
    assert visuals.prepare(tmp_path, cfg) == []
    assert image_service == [(FIRST, cfg['visual_bible'])]
    assert cfg['scenes'][0]['support']['kind'] == 'image'


def test_quota_marker_blocks_agy_until_reset(tmp_path):
    production.atomic_json(tmp_path / visuals.QUOTA_FILE, {'until': visuals.time.time() + 5400})
    assert 'kotası doldu' in visuals.quota_block(tmp_path)
    with pytest.raises(visuals.ImageQuotaError):
        visuals.generate(tmp_path, 'Any scene')
    production.atomic_json(tmp_path / visuals.QUOTA_FILE, {'until': visuals.time.time() - 1})
    assert visuals.quota_block(tmp_path) is None
    assert visuals._reset_seconds('Your quota will reset after 2h30m51s.') == 9051
    assert visuals._reset_seconds('no time') == 3600
