"""Tests for real visuals on all scenes, visible vs/chain/number cards with support, and card photos."""
from __future__ import annotations

import base64
import copy
import json
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import build
import check_scenes
import production
import scene_art
import supporting
import visuals
import worlds

PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+afo0AAAAASUVORK5CYII='
)


@pytest.fixture
def importer(monkeypatch):
    def probe(*args, **kwargs):
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({'streams': [{'codec_type': 'video', 'codec_name': 'png'}]}),
        )
    monkeypatch.setattr(visuals.media_store.subprocess, 'run', probe)


def _vs_scene(**extra):
    scene = {
        'id': 's_vs',
        'start': 1.0,
        'dur': 6.0,
        'speech': 5.5,
        'head': ['MİT', 'GERÇEK'],
        'text': 'Önce böyle sanıldı. Sonra gerçek ortaya çıktı.',
        'visual': 'vs',
        'layout': 'kart',
        'a': {'label': 'MİT', 'text': 'Kumaş şapka daha güvenliydi'},
        'b': {'label': 'GERÇEK', 'text': 'Çelik miğfer hayat kurtardı'},
    }
    scene.update(extra)
    return scene


def _chain_scene(**extra):
    scene = {
        'id': 's_chain',
        'start': 2.0,
        'dur': 7.0,
        'speech': 6.5,
        'head': ['NEDEN', 'ZİNCİR'],
        'text': 'Şarapnel geldi. Miğfer durdurdu. Asker kurtuldu.',
        'visual': 'chain',
        'layout': 'kart',
        'steps': ['Şarapnel gelir', 'Miğfer durdurur', 'Asker kurtulur'],
    }
    scene.update(extra)
    return scene


# ---- 1. Card visibility when support is present ----

@pytest.mark.parametrize('scene_fn', [
    lambda: _vs_scene(support={'kind': 'image', 'src': 'assets/support/bg.jpg', 'alt': 'Arka plan', 'presentation': 'scene'}),
    lambda: _chain_scene(support={'kind': 'image', 'src': 'assets/support/bg.jpg', 'alt': 'Arka plan', 'presentation': 'scene'}),
    lambda: {
        'id': 's_num', 'start': 1.0, 'dur': 5.0, 'speech': 4.5, 'head': ['SAYI', 'KANIT'],
        'text': 'Kırk yedi bin kayıt.', 'visual': 'number', 'layout': 'kart',
        'number': {'value': 47000, 'unit': 'kayıt', 'label': 'Günde okunan'},
        'support': {'kind': 'image', 'src': 'assets/support/bg.jpg', 'alt': 'Arka plan', 'presentation': 'scene'},
    },
])
def test_vs_chain_number_card_stays_visible_with_faded_support_background(scene_fn):
    s = scene_fn()
    markup = build.scene_html(s, worlds.get('gece'))
    assert 'with-support keep-card' in markup
    assert 'class="card ' in markup
    assert 'support-bg' in markup
    # Hiding rule only targets non-keep-card scenes, never .keep-card
    assert '#root .scene.with-support:not(.keep-card) .card { display: none; }' in supporting.CSS
    assert '#root .scene.with-support .card { display: none; }' not in supporting.CSS
    assert re.search(r'\.support\.support-bg\s+\.support-media[^}]*opacity:\s*0\.35', supporting.CSS)


def test_non_card_scene_with_support_does_not_get_keep_card():
    s = {
        'id': 's_none', 'start': 0.0, 'dur': 5.0, 'speech': 4.5, 'head': ['BAŞLIK', 'SATIR'],
        'text': 'Bir sahne.', 'visual': 'none',
        'support': {'kind': 'image', 'src': 'assets/support/bg.jpg', 'alt': 'Arka plan', 'presentation': 'scene'},
    }
    markup = build.scene_html(s, worlds.get('gece'))
    assert 'with-support' in markup
    assert 'keep-card' not in markup
    assert 'support-bg' not in markup


# ---- 2. card_media rendering and byte-identical legacy output ----

def test_vs_and_chain_html_with_and_without_card_media():
    vs_plain = _vs_scene()
    expected_vs_plain = (
        '\n      <div class="card vs">\n'
        '        <div class="vs-a"><b>MİT</b><p>Kumaş şapka daha güvenliydi</p></div>\n'
        '        <div class="vs-line"></div>\n'
        '        <div class="vs-b"><b>GERÇEK</b><p>Çelik miğfer hayat kurtardı</p></div>\n'
        '      </div>'
    )
    assert build.visual_html(vs_plain) == expected_vs_plain

    vs_with = _vs_scene(card_media=['assets/support/cap.jpg', 'assets/support/helmet.jpg'])
    h_vs = build.visual_html(vs_with)
    assert '<img class="vs-photo" src="assets/support/cap.jpg"' in h_vs
    assert '<img class="vs-photo" src="assets/support/helmet.jpg"' in h_vs
    assert h_vs.index('cap.jpg') < h_vs.index('<b>MİT</b>')
    assert h_vs.index('helmet.jpg') < h_vs.index('<b>GERÇEK</b>')

    # Missing second photo falls back to text-only on side b
    vs_partial = _vs_scene(card_media=['assets/support/cap.jpg', None])
    h_partial = build.visual_html(vs_partial)
    assert h_partial.count('<img ') == 1 and 'cap.jpg' in h_partial

    chain_plain = _chain_scene()
    expected_chain_plain = (
        '\n      <div class="card chain">'
        '<div class="chain-step">Şarapnel gelir</div>'
        '<div class="chain-arrow">↓</div>'
        '<div class="chain-step">Miğfer durdurur</div>'
        '<div class="chain-arrow">↓</div>'
        '<div class="chain-step">Asker kurtulur</div>'
        '</div>'
    )
    assert build.visual_html(chain_plain) == expected_chain_plain

    chain_with = _chain_scene(card_media=['assets/support/s1.jpg', None, 'assets/support/s3.jpg'])
    h_chain = build.visual_html(chain_with)
    assert h_chain.count('<img class="chain-photo"') == 2
    assert 'assets/support/s1.jpg' in h_chain and 'assets/support/s3.jpg' in h_chain
    assert '<div class="chain-step">Miğfer durdurur</div>' in h_chain
    assert h_chain.count('<div class="chain-arrow">↓</div>') == 2
    assert h_chain.index('assets/support/s1.jpg') < h_chain.index('<span>Şarapnel gelir</span>')


def test_vs_and_chain_photo_css_dimensions_and_layout():
    assert re.search(r'\.vs-photo\s*\{[^}]*height:\s*240px[^}]*object-fit:\s*cover', build.VS_CSS)
    assert re.search(r'\.card\.vs:has\(\.vs-photo\)\s+b\s*\{[^}]*font-size:\s*34px', build.VS_CSS)
    assert re.search(r'\.card\.vs:has\(\.vs-photo\)\s+p\s*\{[^}]*font-size:\s*40px', build.VS_CSS)
    assert re.search(
        r'\.chain-photo\s*\{[^}]*width:\s*150px[^}]*height:\s*150px[^}]*object-fit:\s*cover[^}]*border-radius:\s*16px',
        build.CHAIN_CSS,
    )
    assert 'flex-direction: column' not in build.CHAIN_CSS.split('.chain-step', 1)[1]
    assert re.search(r'\.card\.chain:has\(\.chain-photo\)\s+\.chain-step\s*\{[^}]*font-size:\s*(?:4[4-9]|50)px', build.CHAIN_CSS)


def test_keep_card_lay_ust_places_head_above_card_and_sub_below_card(tmp_path):
    cfg = {
        'title': 'Test',
        'slug': '99-ust-test',
        'world': 'muze',
        'scenes': [
            _vs_scene(
                layout='ust',
                support={'kind': 'image', 'src': 'assets/support/bg.jpg', 'alt': 'Arka plan', 'presentation': 'scene'},
                card_media=['assets/support/cap.jpg', 'assets/support/helmet.jpg'],
            ),
        ],
    }
    build.build_html(cfg, 6.0, output_root=tmp_path)
    page = (tmp_path / 'index.html').read_text(encoding='utf-8')
    assert 'class="clip scene lay-ust with-support keep-card"' in page
    assert 'class="clip sub card-sub"' in page

    col_m = re.search(r'\.scene\.with-support\.keep-card \.col\s*\{([^}]*)\}', supporting.CSS)
    head_m = re.search(r'\.scene\.with-support\.keep-card \.col > \.head[^{]*\{([^}]*)\}', supporting.CSS)
    card_m = re.search(r'\.scene\.with-support\.keep-card \.col > \.card[^{]*\{([^}]*)\}', supporting.CSS)
    sub_m = re.search(r'\.sub\.card-sub[^{]*\{([^}]*)\}', supporting.CSS)
    assert col_m and head_m and card_m and sub_m
    assert 'display: flex' in col_m.group(1) and 'flex-direction: column' in col_m.group(1)
    assert 'position: relative' in head_m.group(1) and 'position: relative' in card_m.group(1)
    col_pad_top = int(re.search(r'padding:\s*(\d+)px', col_m.group(1)).group(1))
    sub_top = int(re.search(r'top:\s*(\d+)px', sub_m.group(1)).group(1))
    assert sub_top > col_pad_top + 600

    # lay-ust + keep-card: head appears before card in flex-column DOM flow
    sec_m = re.search(r'<section id="sc-s_vs"[^>]*>.*?</section>', page, re.S)
    assert sec_m
    sec_html = sec_m.group(0)
    assert sec_html.index('class="head"') < sec_html.index('class="card vs"')

    # Plain lay-ust (without support) keeps original card-above-head DOM order
    plain_ust = build.scene_html(_vs_scene(layout='ust'), worlds.get('muze'))
    assert plain_ust.index('class="card vs"') < plain_ust.index('class="head"')


def test_story_dev_head_uses_deterministic_fit_before_timeline(tmp_path):
    head = ['KARANLIKTA GÖRMEK İÇİN', 'YANINA BAK']
    cfg = {
        'title': 'Dev Test',
        'slug': '99-dev-test',
        'world': 'muze',
        'scenes': [{
            'id': 'kapanis',
            'start': 0.0,
            'dur': 5.0,
            'speech': 4.5,
            'head': head,
            'text': 'Karanlıkta görmek için yanına bak.',
            'visual': 'none',
            'layout': 'dev',
            'support': {'kind': 'image', 'src': 'assets/support/bg.jpg', 'alt': 'Arka plan', 'presentation': 'scene'},
        }],
    }
    build.build_html(cfg, 5.0, output_root=tmp_path)
    page = (tmp_path / 'index.html').read_text(encoding='utf-8')
    # No clipping overflow: hidden on lay-dev .col
    for rule in re.findall(r'\.scene\.lay-dev \.col\s*\{([^}]*)\}', page):
        assert 'overflow: hidden' not in rule
    # Deterministic fit script runs before gsap.timeline and uses no Date/Math.random
    script = page.split('<script>', 1)[1]
    assert '.scene.lay-dev .col' in script
    assert script.index('.scene.lay-dev .col') < script.index('gsap.timeline')
    assert 'Date' not in script and 'Math.random' not in script


# ---- 3. visuals.prepare(): archive first, then Gemini on non-cinema, quota block, no SVG animation ----

def test_prepare_non_cinema_realistic_tries_archive_then_gemini(tmp_path, monkeypatch, importer):
    archive_queries = []
    gemini_prompts = []

    def fake_archive(root, query):
        archive_queries.append(query)
        if query == 'Brodie helmet WWI':
            return {
                'src': 'assets/support/arch-helmet.jpg',
                'source': 'https://commons.wikimedia.org/wiki/File:Brodie.jpg',
                'credit': 'Imperial War Museum',
                'license': 'Public domain',
            }
        return None

    def fake_generate(root, prompt, *, bible=''):
        gemini_prompts.append(prompt)
        return PNG

    monkeypatch.setattr(visuals.archive, 'fetch_image', fake_archive)
    monkeypatch.setattr(visuals, 'generate', fake_generate)

    cfg = {
        'scenes': [
            {
                'id': 's_arch', 'layout': 'kart', 'visual': 'none', 'text': 'Miğfer dağıtıldı.',
                'visual_plan': {
                    'mode': 'realistic',
                    'prompt': 'Vertical 9:16 photo of a steel Brodie helmet on a wooden table',
                    'archive': 'Brodie helmet WWI',
                },
            },
            {
                'id': 's_gen', 'layout': 'yan', 'visual': 'none', 'text': 'Hastane doldu.',
                'visual_plan': {
                    'mode': 'realistic',
                    'prompt': 'Vertical 9:16 photo of a dimly lit 1915 field hospital tent interior',
                    'archive': 'missing nonexistent query',
                },
            },
        ]
    }
    warnings = visuals.prepare(tmp_path, cfg)
    assert warnings == []
    assert archive_queries == ['Brodie helmet WWI', 'missing nonexistent query']
    assert gemini_prompts == ['Vertical 9:16 photo of a dimly lit 1915 field hospital tent interior']
    assert cfg['scenes'][0]['support']['src'] == 'assets/support/arch-helmet.jpg'
    assert cfg['scenes'][1]['support']['kind'] == 'image'
    assert cfg['scenes'][1]['support']['src'].startswith('assets/support/')


def test_prepare_quota_block_never_calls_generate_and_warns_without_support(tmp_path, monkeypatch):
    monkeypatch.setenv('KOMUR_IMAGE_FALLBACK', 'off')
    production.atomic_json(tmp_path / visuals.QUOTA_FILE, {'until': time.time() + 3600})
    monkeypatch.setattr(visuals.archive, 'fetch_image', lambda root, q: None)
    monkeypatch.setattr(visuals, 'generate', lambda *a, **k: pytest.fail('quota_block aktifken generate çağrılmamalı'))

    cfg = {
        'scenes': [{
            'id': 's1', 'layout': 'kart', 'visual': 'none', 'text': 'Bir sahne.',
            'visual_plan': {
                'mode': 'realistic',
                'prompt': 'Vertical 9:16 moody documentary shot of a vintage field ledger',
            },
        }]
    }
    warnings = visuals.prepare(tmp_path, cfg)
    assert warnings == ['s1: gerçek görsel bulunamadı, sahne görselsiz']
    assert 'support' not in cfg['scenes'][0]


def test_prepare_animation_plan_produces_no_support_and_preview_matches(tmp_path, monkeypatch):
    monkeypatch.setattr(visuals, 'generate', lambda *a, **k: pytest.fail('animation planı generate çağırmamalı'))
    monkeypatch.setattr(visuals.archive, 'fetch_image', lambda *a, **k: pytest.fail('animation planı archive çağırmamalı'))
    cfg = {
        'scenes': [{
            'id': 'legacy', 'layout': 'kart', 'visual': 'none', 'text': 'Eski taslak.',
            'visual_plan': {
                'mode': 'animation',
                'prompt': 'Legacy schematic drawing of a mountain and ash cloud',
                'animation': {
                    'background': '#10141c',
                    'layers': [{'name': 'dag', 'paths': [{'d': 'M0 100 L50 0 L100 100 Z', 'fill': '#ffffff'}]}],
                },
            },
        }]
    }
    assert visuals.prepare(tmp_path, cfg) == []
    assert 'support' not in cfg['scenes'][0]

    rehearsal = copy.deepcopy(cfg)
    assert visuals.preview(rehearsal) == []
    assert 'support' not in rehearsal['scenes'][0]


def test_prepare_resolves_vs_and_chain_card_media_with_archive_and_gemini(tmp_path, monkeypatch, importer):
    monkeypatch.setenv('KOMUR_IMAGE_FALLBACK', 'off')
    def fake_archive(root, query):
        if query == 'cloth cap WWI':
            return {
                'src': 'assets/support/arch-cap.jpg',
                'source': 'https://commons.wikimedia.org/wiki/File:Cap.jpg',
                'credit': 'Archive',
                'license': 'Public domain',
            }
        return None

    calls = []
    def fake_generate(root, prompt, *, bible=''):
        calls.append(prompt)
        if 'fail-me' in prompt:
            raise ValueError('servis yok')
        return PNG

    monkeypatch.setattr(visuals.archive, 'fetch_image', fake_archive)
    monkeypatch.setattr(visuals, 'generate', fake_generate)

    cfg = {
        'scenes': [
            _vs_scene(
                a={'label': 'MİT', 'text': 'Kumaş şapka', 'photo': {'prompt': 'Close-up of a WWI wool cloth service cap', 'archive': 'cloth cap WWI'}},
                b={'label': 'GERÇEK', 'text': 'Çelik miğfer', 'photo': {'prompt': 'Close-up of a dented steel Brodie helmet'}},
            ),
            _chain_scene(
                photos=[
                    {'prompt': 'Close-up of a metal shrapnel fragment on wood'},
                    {'prompt': 'Please fail-me deliberately for fallback test'},
                    {'prompt': 'Close-up of a dented steel Brodie helmet'},  # deduplicates with vs.b
                ]
            ),
        ]
    }
    warnings = visuals.prepare(tmp_path, cfg)
    assert warnings == []
    vs_media = cfg['scenes'][0]['card_media']
    assert vs_media[0] == 'assets/support/arch-cap.jpg'
    assert vs_media[1] and vs_media[1].startswith('assets/support/')

    chain_media = cfg['scenes'][1]['card_media']
    assert len(chain_media) == 3
    assert chain_media[0] and chain_media[0].startswith('assets/support/')
    assert chain_media[1] is None
    assert chain_media[2] == vs_media[1]
    assert len(calls) == 3  # deduplicated Brodie helmet prompt


# ---- 4. check_scenes photo/photos validation ----

def test_check_scenes_validates_vs_photo_and_chain_photos():
    # Valid legacy vs and chain without photos
    errors, _ = check_scenes.validate_variety([_vs_scene(), _chain_scene()])
    assert errors == []

    # Valid vs with photo (with and without archive)
    valid_vs = _vs_scene(
        a={'label': 'A', 'text': 'Birinci', 'photo': {'prompt': 'Close-up of a wool service cap', 'archive': 'wool cap WWI'}},
        b={'label': 'B', 'text': 'İkinci', 'photo': {'prompt': 'Close-up of a steel helmet on table'}},
    )
    valid_chain = _chain_scene(
        photos=[
            {'prompt': 'First step photo description here'},
            {'prompt': 'Second step photo description here', 'archive': 'steel helmet WWI'},
            {'prompt': 'Third step photo description here'},
        ]
    )
    errors, _ = check_scenes.validate_variety([valid_vs, valid_chain])
    assert errors == []

    # Invalid vs photo cases
    for bad_photo in (
        None,
        'not a dict',
        {},
        {'prompt': 'short'},
        {'prompt': 'x' * 601},
        {'prompt': 'Valid prompt length here', 'archive': 'singleword'},
        {'prompt': 'Valid prompt length here', 'archive': 'one two three four five six seven'},
        {'prompt': 'Valid prompt length here', 'archive': 123},
        {'prompt': 'Valid prompt length here', 'unknown': 'x'},
    ):
        bad_vs = _vs_scene(a={'label': 'A', 'text': 'Birinci', 'photo': bad_photo})
        errs, _ = check_scenes.validate_variety([bad_vs])
        assert errs, f'Expected error for bad vs photo: {bad_photo!r}'

    # Invalid chain photos cases (wrong type, mismatched length, bad item)
    for bad_photos in (
        None,
        'not a list',
        [{'prompt': 'Only two photos for three steps'}, {'prompt': 'Second photo description here'}],
        [
            {'prompt': 'First valid prompt description'},
            {'prompt': 'short'},
            {'prompt': 'Third valid prompt description'},
        ],
    ):
        bad_chain = _chain_scene(photos=bad_photos)
        errs, _ = check_scenes.validate_variety([bad_chain])
        assert errs, f'Expected error for bad chain photos: {bad_photos!r}'


def test_validate_plan_accepts_realistic_without_animation():
    assert scene_art.validate_plan({
        'mode': 'realistic',
        'prompt': 'Vertical 9:16 photo of a dented Brodie steel helmet on a wooden desk',
        'archive': 'Brodie helmet WWI',
    }) == []
    # Still rejects invalid animation when animation key is provided
    assert scene_art.validate_plan({
        'mode': 'realistic',
        'prompt': 'Vertical 9:16 photo of a dented Brodie steel helmet on a wooden desk',
        'animation': {'background': 'bad', 'layers': []},
    })
    # Still requires animation when mode is 'animation'
    assert scene_art.validate_plan({
        'mode': 'animation',
        'prompt': 'Legacy animation plan missing layers',
    })
