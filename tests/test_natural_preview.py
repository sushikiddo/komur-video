import copy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build
from app.pipeline import Pipeline
from app import procs
import voice_cache
from test_app_pipeline import pipeline_env
from test_voice_tones import fake_net, preview_cfg


def test_preview_crop_reuses_selected_whole_take_in_final_render(fake_net, tmp_path, monkeypatch):
    cfg = preview_cfg()
    cfg['pronunciations'] = {'Bir':'Bir tane'}
    original = copy.deepcopy(cfg)
    path = build.build_preview(cfg, start_scene=1, end_scene=2)
    assert cfg == original
    report = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
    cfg['voice_take'] = report['take']
    monkeypatch.setattr(build, 'ASSETS', tmp_path / 'assets')
    build.ASSETS.mkdir()
    build.build_voice_whole(cfg)
    assert len(fake_net) == 1
    assert cfg['scenes'][0]['wt'][0][0] == 'Bir.'
    assert cfg['scenes'][0]['wt'][0][2] > .6


def test_preview_does_not_mutate_source_and_new_take_is_explicit(fake_net, tmp_path):
    cfg = preview_cfg()
    original = copy.deepcopy(cfg)
    path = build.build_preview(cfg)
    assert cfg == original
    first = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))['take']
    build.build_preview(cfg, mode='raw')
    assert len(fake_net) == 1
    path = build.build_preview(cfg, new_take=True)
    second = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))['take']
    assert second != first and len(fake_net) == 2
    cfg['voice_take'] = first
    build.build_preview(cfg)
    assert len(fake_net) == 2


@pytest.mark.parametrize('options',[{'mode':'bad'}, {'start_scene':True}, {'end_scene':999}, {'new_take':'yes'}, {'path':'../../a'}])
def test_preview_invalid_options_never_start_worker(pipeline_env, monkeypatch, options):
    draft = pipeline_env/'app/draft/scenes.json'
    draft.write_text(json.dumps(preview_cfg()),encoding='utf-8')
    monkeypatch.setattr(procs, 'run_preview', lambda *args: pytest.fail('must not run'))
    pipe = Pipeline(pipeline_env, sync=True)
    assert pipe.start_preview(options) is False
    assert pipe.lock.acquire(blocking=False)
    pipe.lock.release()


def test_saved_text_change_invalidates_selected_take_and_preview(pipeline_env):
    draft = pipeline_env/'app/draft/scenes.json'
    cfg = preview_cfg()
    cfg['voice_take'] = 'a'*32
    draft.write_text(json.dumps(cfg),encoding='utf-8')
    pipe = Pipeline(pipeline_env, sync=True)
    pipe._status['preview']['state'] = 'ready'
    cfg['scenes'][0]['text'] = 'Başka metin.'
    assert pipe.save_draft(cfg)['ok']
    assert 'voice_take' not in pipe.status()['draft']
    assert pipe.status()['preview']['state'] == 'idle'


def test_settings_and_pronunciations_are_editable_but_provider_remains_fixed(pipeline_env):
    pipe = Pipeline(pipeline_env, sync=True)
    cfg = preview_cfg()
    cfg.update({'max_pause':1.0, 'voice_settings':{'stability':.5},'pronunciations':{'API':'ey pi ay'}})
    assert pipe.save_draft(cfg)['ok']
    saved = pipe.status()['draft']
    assert saved['max_pause'] == 1 and saved['voice_settings']['stability'] == .5
    assert saved['voice'] == 'komur_v2' and saved['pronunciations'] == cfg['pronunciations']
