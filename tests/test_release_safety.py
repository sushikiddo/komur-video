import copy
from pathlib import Path
from types import SimpleNamespace

import pytest

import build
from app import local_voice
import check_scenes
from test_voice_tones import preview_cfg


@pytest.mark.parametrize('ident', [[], {}, 1, None, 'bad" onclick="x', '</script>', 'a b', 'a.b', '1bad'])
def test_scene_ids_rejected_before_any_local_voice_call(ident, monkeypatch):
    cfg = preview_cfg()
    cfg['scenes'][0]['id'] = ident
    monkeypatch.setattr(local_voice, 'synthesize', lambda *a: pytest.fail('must validate before synthesis'))
    assert check_scenes.validate_scene_ids(cfg['scenes'])
    with pytest.raises(ValueError):
        build.build_preview(cfg)
    with pytest.raises(ValueError):
        build.build_voice_whole(copy.deepcopy(cfg))


def test_cover_time_clamped_to_real_video_duration(tmp_path, monkeypatch):
    monkeypatch.setattr(build, 'ROOT', tmp_path)
    monkeypatch.setattr(build, 'TMP', tmp_path/'.build')
    build.TMP.mkdir()
    live_log=build.TMP/'studio-server.log'
    live_log.write_text('owned by the running server')
    (build.TMP/'gap.wav').write_bytes(b'transient')
    monkeypatch.setenv('KOMUR_OUT', str(tmp_path/'out'))
    monkeypatch.setattr(build.subprocess, 'run', lambda *a, **k: SimpleNamespace(returncode=0, stdout='', stderr=''))
    monkeypatch.setattr(build, 'duration', lambda path: 3.)
    calls = []
    def run(*args):
        calls.append(args)
        Path(args[-1]).write_bytes(b'png')
    monkeypatch.setattr(build, 'run', run)
    build.render({'slug':'99-test', 'cover_at':99})
    assert float(calls[0][3]) == pytest.approx(2.92)
    assert live_log.read_text()=='owned by the running server'
    assert not (build.TMP/'gap.wav').exists()


def test_missing_cover_is_render_error(tmp_path, monkeypatch):
    monkeypatch.setattr(build, 'ROOT', tmp_path)
    monkeypatch.setenv('KOMUR_OUT', str(tmp_path/'out'))
    monkeypatch.setattr(build.subprocess, 'run', lambda *a, **k: SimpleNamespace(returncode=0, stdout='', stderr=''))
    monkeypatch.setattr(build, 'duration', lambda path: 3.)
    monkeypatch.setattr(build, 'run', lambda *args: None)
    with pytest.raises(ValueError, match='Kapak'):
        build.render({'slug':'99-test'})


def test_staged_visuals_do_not_request_redundant_background_icons():
    scenes=[{'stage':{'set':'space'}},{'support':{'kind':'diagram'}},{'stage':{'set':'desk'}}]
    assert check_scenes.validate_bg({'scenes':scenes})==([],[])
