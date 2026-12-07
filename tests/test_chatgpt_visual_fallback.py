"""Tests for ChatGPT (Codex CLI) image generation fallback, quota block, and security."""
from __future__ import annotations

import base64
import copy
import json
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import production
import visuals

PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+afo0AAAAASUVORK5CYII='
)
JPG = b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9'


@pytest.fixture
def importer(monkeypatch):
    def probe(*args, **kwargs):
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({'streams': [{'codec_type': 'video', 'codec_name': 'png'}]}),
        )
    monkeypatch.setattr(visuals.media_store.subprocess, 'run', probe)


def _scene_cfg(scenes):
    return {'scenes': scenes}


def _realistic_scene(sid='s1', prompt='Vertical 9:16 photo of a steel Brodie helmet on desk', layout='kart', **extra):
    plan = {'mode': 'realistic', 'prompt': prompt}
    if 'second_prompt' in extra:
        plan['second_prompt'] = extra.pop('second_prompt')
    s = {
        'id': sid,
        'layout': layout,
        'visual': 'none',
        'text': 'Çelik miğfer masada duruyor.',
        'visual_plan': plan,
    }
    s.update(extra)
    return s


def test_generate_chatgpt_runs_codex_in_isolated_scratch_and_ignores_stdout_path(tmp_path, monkeypatch):
    monkeypatch.setenv('PRIVATE_API_KEY', 'must-not-leak')
    monkeypatch.setattr(visuals.shutil, 'which', lambda name: '/usr/local/bin/codex' if name == 'codex' else None)
    outside = tmp_path / 'outside.png'
    outside.write_bytes(JPG)

    def fake_run(args, **kwargs):
        assert args[:3] == ['/usr/local/bin/codex', 'exec', '-C']
        scratch = Path(args[3])
        assert scratch.is_relative_to((tmp_path / '.build/visual-workers').resolve())
        assert '-s' in args and 'workspace-write' in args and '--skip-git-repo-check' in args
        assert 'SCENE DATA:' in args[-1]
        assert kwargs['stdin'] is subprocess.DEVNULL
        assert kwargs['timeout'] == 300
        assert kwargs['capture_output'] is True and kwargs['text'] is True
        assert 'PRIVATE_API_KEY' not in kwargs['env']
        (scratch / 'shot.png').write_bytes(PNG)
        # Stdout points to another file on purpose; generate_chatgpt must ignore printed paths.
        return SimpleNamespace(returncode=0, stdout=str(outside), stderr='')

    monkeypatch.setattr(visuals.subprocess, 'run', fake_run)
    assert visuals.generate_chatgpt(tmp_path, 'Brodie helmet on wooden field table') == PNG


@pytest.mark.parametrize('setup_fn', [
    lambda d: None,  # dosya yok
    lambda d: ((d / 'a.png').write_bytes(PNG), (d / 'b.png').write_bytes(PNG)),  # birden fazla dosya
    lambda d: (d / 'shot.png').write_bytes(b'<html>not an image</html>'),  # yanlış imza
    lambda d: (d / 'shot.png').write_bytes(b''),  # 0 bayt
    lambda d: (d / 'shot.png').write_bytes(PNG + b'x' * 50),  # 15 MB (testte düşürülmüş) sınırı aşımı
])
def test_generate_chatgpt_rejects_missing_multiple_bad_signature_or_oversized_file(tmp_path, monkeypatch, setup_fn):
    monkeypatch.setattr(visuals, 'CHATGPT_MAX_BYTES', 100)
    monkeypatch.setattr(visuals.shutil, 'which', lambda name: '/usr/local/bin/codex' if name == 'codex' else None)

    def fake_run(args, **kwargs):
        setup_fn(Path(args[3]))
        return SimpleNamespace(returncode=0, stdout='shot.png', stderr='')

    monkeypatch.setattr(visuals.subprocess, 'run', fake_run)
    with pytest.raises(ValueError):
        visuals.generate_chatgpt(tmp_path, 'A steel helmet on desk')


SESSION = '01a24b75-cd2a-74b3-8ec4-d7dc5d4d176a'


def _codex_session_run(tmp_path, monkeypatch, images, session_line=f'session id: {SESSION}'):
    """Codex resmi kendi oturum klasörüne üretir ama scratch'e kopyalayamaz (Windows korumalı alanı)."""
    home = tmp_path / 'codex-home'
    monkeypatch.setenv('CODEX_HOME', str(home))
    monkeypatch.setattr(visuals.shutil, 'which', lambda name: '/usr/local/bin/codex' if name == 'codex' else None)

    def fake_run(args, **kwargs):
        folder = home / 'generated_images' / SESSION
        folder.mkdir(parents=True)
        for name, data in images.items():
            (folder / name).write_bytes(data)
        return SimpleNamespace(returncode=0, stdout='Copy-Item erişim reddedildi', stderr=session_line)

    monkeypatch.setattr(visuals.subprocess, 'run', fake_run)


def test_generate_chatgpt_takes_image_from_codex_session_folder_when_copy_fails(tmp_path, monkeypatch):
    _codex_session_run(tmp_path, monkeypatch, {'exec-1.png': PNG})
    assert visuals.generate_chatgpt(tmp_path, 'Red kayak on grey sea') == PNG


@pytest.mark.parametrize('images,session_line', [
    ({'a.png': PNG, 'b.png': PNG}, f'session id: {SESSION}'),  # birden fazla resim
    ({'exec-1.png': PNG}, 'no session header'),  # oturum kimliği yok
    ({'exec-1.png': PNG}, 'session id: ../../outside'),  # geçersiz kimlik
])
def test_generate_chatgpt_session_folder_fallback_is_strict(tmp_path, monkeypatch, images, session_line):
    _codex_session_run(tmp_path, monkeypatch, images, session_line)
    with pytest.raises(ValueError):
        visuals.generate_chatgpt(tmp_path, 'Red kayak on grey sea')


def test_gemini_quota_error_falls_back_to_chatgpt_including_second_and_card_photos(tmp_path, monkeypatch):
    monkeypatch.delenv('KOMUR_IMAGE_FALLBACK', raising=False)
    monkeypatch.setattr(visuals, 'generate', lambda *a, **k: (_ for _ in ()).throw(visuals.ImageQuotaError('Gemini görsel kotası doldu')))
    monkeypatch.setattr(visuals.shutil, 'which', lambda name: '/usr/local/bin/codex' if name == 'codex' else None)

    codex_prompts = []

    def fake_run(args, **kwargs):
        if args and str(args[0]) == 'ffprobe':
            return SimpleNamespace(
                returncode=0,
                stdout=json.dumps({'streams': [{'codec_type': 'video', 'codec_name': 'png'}]}),
            )
        codex_prompts.append(args[-1])
        scratch = Path(args[3])
        # Give distinct bytes per call so src != second_src
        (scratch / 'shot.png').write_bytes(PNG + f'-{len(codex_prompts)}'.encode())
        return SimpleNamespace(returncode=0, stdout='shot.png', stderr='')

    monkeypatch.setattr(visuals.subprocess, 'run', fake_run)

    cfg = _scene_cfg([
        _realistic_scene(
            sid='hook',
            layout='sinema',
            prompt='Vertical 9:16 photo of a steel helmet on wooden table',
            second_prompt='Vertical 9:16 photo of an open field hospital ledger book',
        ),
        {
            'id': 'compare',
            'layout': 'kart',
            'visual': 'vs',
            'text': 'Kumaş şapka yerine çelik miğfer.',
            'a': {'label': 'ÖNCE', 'text': 'Kumaş şapka', 'photo': {'prompt': 'Close-up of a WWI wool cloth service cap'}},
            'b': {'label': 'SONRA', 'text': 'Çelik miğfer', 'photo': {'prompt': 'Vertical 9:16 photo of a steel helmet on wooden table'}},
        },
    ])
    logs = []
    progress = []
    warnings = visuals.prepare(tmp_path, cfg, log=logs.append, progress=lambda done, total: progress.append((done, total)))
    assert warnings == []
    # hook main, vs.a (vs.b deduplicated with hook main); the optional second shot is skipped on slow ChatGPT
    assert len(codex_prompts) == 2
    assert progress == [(0, 2), (1, 2), (2, 2)]

    support = cfg['scenes'][0]['support']
    assert support['kind'] == 'image'
    assert support['credit'] == visuals.CHATGPT_CREDIT
    assert support['source'] == visuals.CHATGPT_SOURCE_LABEL
    assert 'second_src' not in support
    assert any('hook: görsel hazır (ChatGPT).' in line for line in logs)

    vs_media = cfg['scenes'][1]['card_media']
    assert len(vs_media) == 2 and all(m and m.startswith('assets/support/') for m in vs_media)
    assert vs_media[1] == support['src']

    # Manifest stores ChatGPT credit under the unchanged key_for() key
    key = visuals.key_for('Vertical 9:16 photo of a steel helmet on wooden table')
    manifest = json.loads((tmp_path / '.studio/visual-cache' / (key + '.json')).read_text(encoding='utf-8'))
    assert manifest['credit'] == visuals.CHATGPT_CREDIT

    # Second prepare() reuses cache regardless of provider and never calls either generator
    monkeypatch.setattr(visuals, 'generate', lambda *a, **k: pytest.fail('cache hit must not call Gemini'))
    monkeypatch.setattr(visuals, 'generate_chatgpt', lambda *a, **k: pytest.fail('cache hit must not call ChatGPT'))
    again = _scene_cfg([_realistic_scene(sid='hook', layout='sinema', prompt='Vertical 9:16 photo of a steel helmet on wooden table')])
    again_logs = []
    assert visuals.prepare(tmp_path, again, log=again_logs.append) == []
    assert again['scenes'][0]['support']['credit'] == visuals.CHATGPT_CREDIT
    assert any('hook: görsel hazır (ChatGPT).' in line for line in again_logs)


def test_gemini_quota_block_skips_agy_and_calls_chatgpt(tmp_path, monkeypatch, importer):
    monkeypatch.delenv('KOMUR_IMAGE_FALLBACK', raising=False)
    production.atomic_json(tmp_path / visuals.QUOTA_FILE, {'until': time.time() + 3600})
    monkeypatch.setattr(visuals, 'generate', lambda *a, **k: pytest.fail('quota_block aktifken agy çağrılmamalı'))

    chatgpt_calls = []

    def fake_chatgpt(root, prompt, *, bible=''):
        chatgpt_calls.append(prompt)
        return PNG

    monkeypatch.setattr(visuals, 'generate_chatgpt', fake_chatgpt)
    cfg = _scene_cfg([_realistic_scene()])
    logs = []
    assert visuals.prepare(tmp_path, cfg, log=logs.append) == []
    assert len(chatgpt_calls) == 1
    assert cfg['scenes'][0]['support']['kind'] == 'image'
    assert cfg['scenes'][0]['support']['credit'] == visuals.CHATGPT_CREDIT
    assert any('görsel hazır (ChatGPT).' in line for line in logs)


def test_chatgpt_quota_error_writes_block_and_stops_remaining_items(tmp_path, monkeypatch):
    monkeypatch.delenv('KOMUR_IMAGE_FALLBACK', raising=False)
    production.atomic_json(tmp_path / visuals.QUOTA_FILE, {'until': time.time() + 3600})
    monkeypatch.setattr(visuals, 'generate', lambda *a, **k: pytest.fail('Gemini bloklu'))
    monkeypatch.setattr(visuals.shutil, 'which', lambda name: '/usr/local/bin/codex' if name == 'codex' else None)

    run_calls = []

    def fake_run(args, **kwargs):
        run_calls.append(args[-1])
        return SimpleNamespace(returncode=1, stdout='', stderr='Error: usage limit reached, reset after 1h30m')

    monkeypatch.setattr(visuals.subprocess, 'run', fake_run)
    cfg = _scene_cfg([
        _realistic_scene('s1', 'First unique documentary photo prompt'),
        _realistic_scene('s2', 'Second unique documentary photo prompt'),
        _realistic_scene('s3', 'Third unique documentary photo prompt'),
    ])
    warnings = visuals.prepare(tmp_path, cfg)
    assert len(run_calls) == 1  # İlk ChatGPT kota hatasından sonra kalanlar ChatGPT'ye gönderilmez
    assert len(warnings) == 3
    assert all('support' not in s for s in cfg['scenes'])

    quota_path = tmp_path / visuals.CHATGPT_QUOTA_FILE
    assert quota_path.is_file()
    saved = json.loads(quota_path.read_text(encoding='utf-8'))
    assert saved['until'] > time.time() + 5000
    assert 'ChatGPT görsel kotası doldu' in (visuals.chatgpt_quota_block(tmp_path) or '')

    # Doğrudan çağrıda da blok dosyası codex'i engeller
    with pytest.raises(visuals.ChatGPTQuotaError):
        visuals.generate_chatgpt(tmp_path, 'Any prompt')
    assert len(run_calls) == 1


def test_fallback_off_env_never_calls_chatgpt(tmp_path, monkeypatch):
    monkeypatch.setenv('KOMUR_IMAGE_FALLBACK', 'off')
    monkeypatch.setattr(visuals, 'generate', lambda *a, **k: (_ for _ in ()).throw(ValueError('gemini hata')))
    monkeypatch.setattr(visuals, 'generate_chatgpt', lambda *a, **k: pytest.fail('KOMUR_IMAGE_FALLBACK=off iken ChatGPT çağrılmamalı'))

    cfg = _scene_cfg([_realistic_scene()])
    warnings = visuals.prepare(tmp_path, cfg)
    assert warnings == ['s1: gerçek görsel bulunamadı, sahne görselsiz']
    assert 'support' not in cfg['scenes'][0]


def test_missing_codex_leaves_scene_without_support_and_warns(tmp_path, monkeypatch):
    monkeypatch.delenv('KOMUR_IMAGE_FALLBACK', raising=False)
    monkeypatch.setattr(visuals, 'generate', lambda *a, **k: (_ for _ in ()).throw(ValueError('gemini hata')))
    monkeypatch.setattr(visuals.shutil, 'which', lambda name: None)

    cfg = _scene_cfg([_realistic_scene()])
    warnings = visuals.prepare(tmp_path, cfg)
    assert warnings == ['s1: gerçek görsel bulunamadı, sahne görselsiz']
    assert 'support' not in cfg['scenes'][0]
