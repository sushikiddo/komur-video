"""Ağsız birim testleri: Wikimedia Commons arşiv görseli arama, süzme, önbellek ve visuals.prepare düşüş yolu."""
from __future__ import annotations

import hashlib
import json
import time

import pytest

import archive
import media_store
import scene_art
import visuals


def _minimal_art():
    return {
        'background': '#10141c',
        'layers': [
            {
                'name': 'kutu',
                'paths': [{'d': 'M10 10 L100 10 L100 100 Z', 'fill': '#ffffff', 'stroke': 'none', 'width': 0}],
            }
        ],
    }


def _cinema_cfg(archive_query='Harvard Mark II moth logbook'):
    plan = {
        'mode': 'realistic',
        'prompt': 'Close-up of an old engineering logbook page with a taped moth on wooden desk',
        'animation': _minimal_art(),
    }
    if archive_query is not None:
        plan['archive'] = archive_query
    return {
        'scenes': [
            {
                'id': 's1',
                'layout': 'sinema',
                'text': 'İlk bilgisayar hatası gerçekten bir güveydi.',
                'visual_plan': plan,
            }
        ]
    }


def _commons_response(pages: dict) -> bytes:
    return json.dumps({'query': {'pages': pages}}).encode('utf-8')


@pytest.mark.parametrize('name,expected', [
    ('Public domain', True),
    ('PD', True),
    ('PD-US', True),
    ('PD-USGov-NASA', True),
    ('CC0', True),
    ('CC0 1.0', True),
    ('CC BY 4.0', True),
    ('CC-BY-2.0', True),
    ('CC BY-SA 4.0', False),
    ('CC BY-NC 2.0', False),
    ('CC BY-ND', False),
    ('CC BY-NC-SA 3.0', False),
    ('', False),
    ('GFDL', False),
])
def test_allowed_license(name, expected):
    assert archive.allowed_license(name) is expected


def test_search_orders_by_index_and_strips_artist_html():
    long_artist = '<a href="https://example.com">Grace <b>Hopper</b></a> ' + ('x' * 250)
    payload = _commons_response({
        '2': {
            'index': 2,
            'title': 'File:Second_moth.jpg',
            'imageinfo': [{
                'width': 1200,
                'height': 900,
                'url': 'https://upload.wikimedia.org/second.jpg',
                'descriptionurl': 'https://commons.wikimedia.org/wiki/File:Second_moth.jpg',
                'mime': 'image/jpeg',
                'extmetadata': {
                    'LicenseShortName': {'value': 'CC BY 4.0'},
                    'Artist': {'value': '<span>Photographer</span>'},
                    'LicenseUrl': {'value': 'https://creativecommons.org/licenses/by/4.0'},
                },
            }],
        },
        '1': {
            'index': 1,
            'title': 'File:First_moth.jpg',
            'imageinfo': [{
                'width': 2000,
                'height': 1600,
                'thumburl': 'https://upload.wikimedia.org/1600px-first.jpg',
                'url': 'https://upload.wikimedia.org/first.jpg',
                'descriptionurl': 'https://commons.wikimedia.org/wiki/File:First_moth.jpg',
                'mime': 'image/jpeg',
                'extmetadata': {
                    'LicenseShortName': {'value': 'Public domain'},
                    'Artist': {'value': long_artist},
                    'LicenseUrl': {'value': ''},
                },
            }],
        },
    })
    seen_urls = []

    def fake_fetch(url):
        seen_urls.append(url)
        return payload

    results = archive.search('Harvard Mark II moth', fetch=fake_fetch)
    assert len(results) == 2
    assert 'filetype%3Abitmap' in seen_urls[0]
    assert results[0]['title'] == 'File:First_moth.jpg'
    assert results[0]['url'] == 'https://upload.wikimedia.org/1600px-first.jpg'
    assert '<' not in results[0]['artist'] and '>' not in results[0]['artist']
    assert results[0]['artist'].startswith('Grace Hopper')
    assert len(results[0]['artist']) == 200
    assert results[1]['title'] == 'File:Second_moth.jpg'
    assert results[1]['url'] == 'https://upload.wikimedia.org/second.jpg'


def test_pick_filters_mime_size_license_and_title_word():
    base = {
        'title': 'File:Harvard_Mark_II_moth_logbook.jpg',
        'page': 'https://commons.wikimedia.org/wiki/File:Harvard_Mark_II_moth_logbook.jpg',
        'url': 'https://upload.wikimedia.org/moth.jpg',
        'width': 1600,
        'height': 1200,
        'mime': 'image/jpeg',
        'license': 'Public domain',
        'artist': 'US Navy',
        'license_url': '',
    }
    candidates = [
        {**base, 'mime': 'image/svg+xml'},
        {**base, 'width': 699, 'height': 1200},
        {**base, 'license': 'CC BY-SA 4.0'},
        {**base, 'title': 'File:Unrelated_photo_1947.jpg'},
        {**base, 'mime': 'image/png', 'title': 'File:Moth_relay_1947.png'},  # yalnız 1 kelime eşleşir -> elenir
        {**base, 'mime': 'image/png', 'title': 'File:Harvard_moth_relay_1947.png'},
    ]
    chosen = archive.pick(candidates, 'Harvard Mark II moth logbook')
    assert chosen is candidates[-1]


def test_pick_rejects_irrelevant_titles_supports_plurals_and_returns_none():
    base = {
        'page': 'https://commons.wikimedia.org/wiki/File:Example.jpg',
        'url': 'https://upload.wikimedia.org/example.jpg',
        'width': 1600,
        'height': 1200,
        'mime': 'image/jpeg',
        'license': 'Public domain',
        'artist': 'Archive',
        'license_url': '',
        'description': '',
    }
    badge = {**base, 'title': 'File:British_Army_Regimental_Badge.jpg', 'description': 'Emblem of a regiment'}
    cap = {**base, 'title': 'File:British_service_cap_1914.jpg'}
    assert archive.pick([badge], 'British army service cap 1914') is None
    assert archive.pick([badge, cap], 'British army service cap 1914') is cap

    trench_only = {**base, 'title': 'File:Western_Front_trench_landscape_1916.jpg'}
    soldiers_helmets = {
        **base,
        'title': 'File:WWI_Soldiers_wearing_Brodie_helmets.jpg',
        'description': 'Infantry in a muddy trench',
    }
    assert archive.pick([trench_only], 'Brodie helmet soldier trench') is None
    assert archive.pick([trench_only, soldiers_helmets], 'Brodie helmet soldier trench') is soldiers_helmets

    # Tek anlamlı kelimeli sorgu en az 2 kelime kuralını karşılayamaz -> None
    assert archive.pick([{**base, 'title': 'File:Moth.jpg'}], 'the moth') is None


def test_fetch_image_ignores_stale_cache_violating_strict_pick(tmp_path, monkeypatch):
    query = 'Brodie helmet soldier trench'
    cache_dir = tmp_path / '.build' / 'archive'
    cache_dir.mkdir(parents=True)
    cache_file = cache_dir / f'{hashlib.sha256(query.encode("utf-8")).hexdigest()}.json'
    # Eski kural zamanında tek kelimeyle ("trench") önbelleğe yazılmış alakasız kayıt
    cache_file.write_text(json.dumps({
        'src': 'assets/support/old-trench.jpg',
        'source': 'https://commons.wikimedia.org/wiki/File:Western_Front_trench_landscape_1916.jpg',
        'credit': 'IWM',
        'license': 'Public domain',
    }), encoding='utf-8')

    calls = []

    def fake_fetch(url):
        calls.append(url)
        return _commons_response({
            '1': {
                'index': 1,
                'title': 'File:Western_Front_trench_landscape_1916.jpg',
                'imageinfo': [{
                    'width': 1600,
                    'height': 1200,
                    'thumburl': 'https://upload.wikimedia.org/trench.jpg',
                    'descriptionurl': 'https://commons.wikimedia.org/wiki/File:Western_Front_trench_landscape_1916.jpg',
                    'mime': 'image/jpeg',
                    'extmetadata': {'LicenseShortName': {'value': 'Public domain'}},
                }],
            }
        })

    assert archive.fetch_image(tmp_path, query, fetch=fake_fetch) is None
    assert len(calls) == 1
    assert json.loads(cache_file.read_text(encoding='utf-8')).get('none') is True


def test_fetch_image_caches_result_and_skips_second_fetch(tmp_path, monkeypatch):
    query = 'Harvard Mark II moth logbook'
    api_payload = _commons_response({
        '10': {
            'index': 1,
            'title': 'File:Harvard_moth.jpg',
            'imageinfo': [{
                'width': 1600,
                'height': 1200,
                'thumburl': 'https://upload.wikimedia.org/1600px-Harvard_moth.jpg',
                'descriptionurl': 'https://commons.wikimedia.org/wiki/File:Harvard_moth.jpg',
                'mime': 'image/jpeg',
                'extmetadata': {
                    'LicenseShortName': {'value': 'Public domain'},
                    'Artist': {'value': '<b>US Navy</b>'},
                },
            }],
        }
    })
    calls = []

    def fake_fetch(url):
        calls.append(url)
        if 'api.php' in url:
            return api_payload
        return b'\xff\xd8\xff\xe0fakejpeg'

    imported = {}

    def fake_import(root, name, data, metadata=None):
        imported['name'] = name
        imported['data'] = data
        imported['metadata'] = metadata
        return 'assets/support/cached-moth.jpg'

    monkeypatch.setattr(media_store, 'import_media', fake_import)

    first = archive.fetch_image(tmp_path, query, fetch=fake_fetch)
    assert first == {
        'src': 'assets/support/cached-moth.jpg',
        'source': 'https://commons.wikimedia.org/wiki/File:Harvard_moth.jpg',
        'credit': 'US Navy',
        'license': 'Public domain',
    }
    assert len(calls) == 2
    assert imported['metadata'] == {
        'source': 'https://commons.wikimedia.org/wiki/File:Harvard_moth.jpg',
        'credit': 'US Navy',
        'license': 'Public domain',
    }

    second = archive.fetch_image(tmp_path, query, fetch=fake_fetch)
    assert second == first
    assert len(calls) == 2


def test_fetch_image_caches_none_for_seven_days(tmp_path):
    query = 'nonexistent vintage widget'
    calls = []

    def fake_fetch(url):
        calls.append(url)
        return _commons_response({})

    assert archive.fetch_image(tmp_path, query, fetch=fake_fetch) is None
    assert len(calls) == 1

    assert archive.fetch_image(tmp_path, query, fetch=fake_fetch) is None
    assert len(calls) == 1

    cache_file = tmp_path / '.build' / 'archive' / f'{hashlib.sha256(query.encode("utf-8")).hexdigest()}.json'
    saved = json.loads(cache_file.read_text(encoding='utf-8'))
    assert saved['none'] is True
    saved['at'] = time.time() - (8 * 24 * 3600)
    cache_file.write_text(json.dumps(saved), encoding='utf-8')

    assert archive.fetch_image(tmp_path, query, fetch=fake_fetch) is None
    assert len(calls) == 2


def test_fetch_image_returns_none_on_network_error(tmp_path):
    def broken_fetch(url):
        raise OSError('connection refused')

    assert archive.fetch_image(tmp_path, 'Harvard Mark II moth', fetch=broken_fetch) is None
    cache_dir = tmp_path / '.build' / 'archive'
    assert not cache_dir.exists() or not list(cache_dir.iterdir())


def test_validate_plan_archive_rules():
    base = {
        'mode': 'realistic',
        'prompt': 'Historical photograph of the Harvard Mark II computer relay panel',
        'animation': _minimal_art(),
    }
    assert scene_art.validate_plan({**base, 'archive': 'Harvard Mark II moth logbook'}) == []
    for bad in ('moth', 'one two three four five six seven', '', 123, ('a' * 41) + ' ' + ('b' * 41)):
        errors = scene_art.validate_plan({**base, 'archive': bad})
        assert 'Görsel planı archive 2–6 kelimelik İngilizce arama sorgusu olmalı.' in errors


def test_visuals_prepare_uses_archive_without_calling_generate(tmp_path, monkeypatch):
    cfg = _cinema_cfg('Harvard Mark II moth logbook')
    logs = []

    monkeypatch.setattr(visuals.archive, 'fetch_image', lambda root, query: {
        'src': 'assets/support/arch-moth.jpg',
        'source': 'https://commons.wikimedia.org/wiki/File:H96566k.jpg',
        'credit': 'Naval Surface Warfare Center',
        'license': 'Public domain',
    })

    def fail_generate(*args, **kwargs):
        raise AssertionError('arşiv bulunduğunda Gemini generate çağrılmamalı')

    monkeypatch.setattr(visuals, 'generate', fail_generate)

    warnings = visuals.prepare(tmp_path, cfg, log=logs.append)
    assert warnings == []
    support = cfg['scenes'][0]['support']
    assert support['kind'] == 'image'
    assert support['src'] == 'assets/support/arch-moth.jpg'
    assert support['source'] == 'https://commons.wikimedia.org/wiki/File:H96566k.jpg'
    assert support['credit'] == 'Naval Surface Warfare Center'
    assert support['license'] == 'Public domain'
    assert any('görsel hazır (arşiv).' in line for line in logs)


def test_visuals_prepare_falls_back_to_gemini_when_archive_missing(tmp_path, monkeypatch):
    cfg = _cinema_cfg('Harvard Mark II moth logbook')
    logs = []
    generated = []

    monkeypatch.setattr(visuals.archive, 'fetch_image', lambda root, query: None)

    def fake_generate(root, prompt, bible=''):
        generated.append(prompt)
        return b'\x89PNG\r\n\x1a\nfakepng'

    def fake_import(root, name, data, metadata=None):
        dest = tmp_path / 'assets' / 'support' / 'gen-moth.png'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return 'assets/support/gen-moth.png'

    monkeypatch.setattr(visuals, 'generate', fake_generate)
    monkeypatch.setattr(media_store, 'import_media', fake_import)

    warnings = visuals.prepare(tmp_path, cfg, log=logs.append)
    assert warnings == []
    assert len(generated) == 1
    support = cfg['scenes'][0]['support']
    assert support['kind'] == 'image'
    assert support['src'] == 'assets/support/gen-moth.png'
    assert support['source'] == visuals.SOURCE_LABEL
    assert support['credit'] == visuals.CREDIT
    assert any('görsel hazır (Gemini).' in line for line in logs)
