import json
import pytest
from app.pipeline import Pipeline
from app import core
from test_app_pipeline import pipeline_env
from test_story_integration import cfg
import draft_store
import voice_cache
import build


def prepare(root):
    path=root/'app/draft/scenes.json'
    path.write_text(json.dumps(cfg()),encoding='utf-8')
    return path


def test_stale_browser_save_keeps_newer_draft(pipeline_env):
    path=prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    revision=pipe.status()['draft_revision']
    data=cfg();data['title']='İlk sekmenin kaydı'
    assert pipe.save_draft(data,base_revision=revision)['ok']
    second=cfg();second['title']='Eski sekme'
    result=pipe.save_draft(second,base_revision=revision)
    assert not result['ok'] and result['conflict']
    assert json.loads(path.read_text(encoding='utf-8'))['title']=='İlk sekmenin kaydı'


def test_status_during_save_never_pairs_old_draft_with_new_revision(pipeline_env,monkeypatch):
    path=prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    initial=pipe.status()
    check=pipe._check
    during=[]
    def capture(path):
        during.append(pipe.status())  # disk already replaced; memory not yet published
        return check(path)
    monkeypatch.setattr(pipe,'_check',capture)
    data=cfg();data['title']='Yeni kayıt'
    assert pipe.save_draft(data)['ok']
    assert during[0]['draft']==initial['draft']
    assert during[0]['draft_revision']==initial['draft_revision']
    assert not pipe.save_draft(initial['draft'],base_revision=during[0]['draft_revision'])['ok']


def test_save_returns_current_revision_and_keeps_cover_choice(pipeline_env):
    prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    data=cfg();data['cover_at']=4.2
    result=pipe.save_draft(data,base_revision=pipe.status()['draft_revision'])
    assert result['ok'] and result['draft_revision']==pipe.status()['draft_revision']
    assert pipe.status()['draft']['cover_at']==4.2
    data['cover_at']=float('nan')
    assert not pipe.save_draft(data)['ok']


def test_save_strips_legacy_or_injected_runtime_metadata(pipeline_env):
    path=prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    original=path.read_bytes();data=cfg();data['scenes'][0]['_bgart']={'main':'injected'}
    assert pipe.save_draft(data)['ok']
    assert '_bgart' not in json.loads(path.read_text())['scenes'][0]


def test_history_restore_preserves_settings_and_respects_busy_lock(pipeline_env):
    prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    first=pipe.status()['draft_revision']
    data=cfg();data['title']='Yeni başlık'
    assert pipe.save_draft(data)['ok']
    assert pipe.restore_draft(first)['ok']
    assert pipe.status()['draft']['title']==cfg()['title']
    pipe.lock.acquire()
    try:assert pipe.restore_draft(first)['message']=='meşgul'
    finally:pipe.lock.release()


def test_preview_and_take_reads_do_not_generate_voice(pipeline_env,monkeypatch):
    prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    def generate(path):path.write_bytes(b'cached voice');return [{'w':'Bir','s':0,'e':.3}]
    ident,_,_=voice_cache.obtain(pipeline_env/'.voice-cache',build.voice_request(pipe.status()['draft']),generate)
    assert pipe.take_file(ident).read_bytes()==b'cached voice'
    assert pipe.take_file('../.env') is None and pipe.take_file('f'*32) is None
    monkeypatch.setattr(build,'build_voice',lambda *a,**k:pytest.fail('visual preview must not spend credits'))
    result=pipe.visual_preview()
    assert result['ok'] and result['timing']=='estimated'


def test_importing_new_voice_request_keeps_a_valid_selected_take(pipeline_env):
    prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    data=cfg();data['voice_settings']={'stability':.51,'similarity_boost':.75}
    data=core.sync_say(core.apply_fixed(data,pipe.read_committed()))
    def generate(path):path.write_bytes(b'cached');return [{'w':'Bir','s':0,'e':.3}]
    selected,_,_=voice_cache.obtain(pipeline_env/'.voice-cache',build.voice_request(data),generate)
    data['voice_take']=selected
    assert pipe.save_draft(data)['ok']
    assert pipe.status()['draft']['voice_take']==selected
    assert pipe.take_file(selected).read_bytes()==b'cached'


def test_recent_world_is_still_selectable(pipeline_env,monkeypatch):
    prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    monkeypatch.setattr(pipe,'_banned',lambda nn:['muze'])
    world=next(w for w in pipe.status()['worlds'] if w['id']=='muze')
    assert world['allowed'] and world['recent']
