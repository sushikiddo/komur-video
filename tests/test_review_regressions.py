import copy
import json
from pathlib import Path
import sys
import threading
import urllib.request
import urllib.error

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build
from app.pipeline import Pipeline
from app import procs
from app.server import make_server
from test_app_pipeline import pipeline_env
from test_voice_tones import fake_net, preview_cfg


def test_malformed_draft_still_has_readable_status(pipeline_env):
    cfg = preview_cfg()
    del cfg['scenes'][0]['text']
    (pipeline_env/'app/draft/scenes.json').write_text(json.dumps(cfg),encoding='utf-8')
    assert Pipeline(pipeline_env).status()['draft']['scenes']


def test_punctuation_only_tokens_are_rejected_before_paid_generation(fake_net):
    cfg=preview_cfg()
    cfg['scenes'][0]['text']='Bir — iki.'
    with pytest.raises(ValueError,match='noktalama'):
        build.build_preview(cfg)
    assert fake_net == []


def test_root_preview_music_writeback_is_isolated(fake_net,tmp_path,monkeypatch):
    cfg=preview_cfg()
    cfg['music']={'mood':'ambient'}
    committed=tmp_path/'scenes.json'
    committed.write_text(json.dumps(cfg),encoding='utf-8')
    before=committed.read_bytes()
    def track(work,total,path,*args,**kw):
        data=json.loads(Path(path).read_text(encoding='utf-8'))
        data['music']['id']='chosen'
        Path(path).write_text(json.dumps(data),encoding='utf-8')
        return None
    monkeypatch.setattr(build.music,'ensure_track',track)
    build.build_preview(cfg,scenes_path=committed)
    assert committed.read_bytes()==before


def test_independent_previews_never_share_output_or_report(fake_net):
    cfg=preview_cfg()
    first=build.build_preview(cfg)
    before=first.read_bytes()
    second=build.build_preview(cfg,new_take=True)
    assert first != second and first.read_bytes()==before
    assert first.with_suffix('.json').is_file() and second.with_suffix('.json').is_file()


def test_scene_tone_changes_acting_without_changing_audio_energy():
    cfg={'slug':'test','_envelope':[(0,.5),(.5,0)],'scenes':[{'id':'x','visual':'none','start':0,'dur':2,'speech':1,'tone':'fisilti'}]}
    first=build.komur_js(cfg,2,[])
    cfg['scenes'][0]['tone']='saskin'
    assert build.komur_js(cfg,2,[]) != first


def test_invalid_json_cannot_dispatch_paid_preview():
    class Pipe:
        called=0
        def start_preview(self,*a):
            self.called+=1
            return True
    pipe=Pipe()
    server=make_server(pipe,port=0)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        url=f'http://127.0.0.1:{server.server_address[1]}/api/preview'
        for payload in (b'{broken',b'null',b'[]',b'',b'42'):
            req=urllib.request.Request(url,data=payload,headers={'Content-Type':'application/json'})
            with pytest.raises(urllib.error.HTTPError) as exc:
                urllib.request.urlopen(req)
            assert exc.value.code==400
        assert pipe.called==0
    finally:
        server.shutdown(); server.server_close()


def test_macos_say_path_derives_energy_from_assembled_dry_audio(tmp_path,monkeypatch):
    from array import array
    monkeypatch.setattr(build.sys,'platform','darwin')
    monkeypatch.setattr(build,'TMP',tmp_path/'.build')
    monkeypatch.setattr(build,'ASSETS',tmp_path/'assets')
    monkeypatch.setattr(build,'run',lambda *a:None)
    monkeypatch.setattr(build,'duration',lambda p:1.0)
    seen=[]
    monkeypatch.setattr(build.speech_audio,'read_pcm',lambda p:seen.append(p) or array('h',[1000]*44100))
    cfg={'engine':'say','voice':'Yelda','rate':'170','gap':.1,'scenes':[{'text':'Merhaba','say':'Merhaba'}]}
    build.build_voice(cfg)
    assert cfg['_envelope'] and seen==[tmp_path/'assets/voice.m4a']


def test_render_cleanup_preserves_preview_directories(tmp_path,monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(build,'ROOT',tmp_path)
    monkeypatch.setattr(build,'TMP',tmp_path/'.build')
    monkeypatch.setenv('KOMUR_OUT',str(tmp_path/'out'))
    live=tmp_path/'.build/previews/active'
    live.mkdir(parents=True)
    (live/'preview.mp3').write_bytes(b'audio')
    history=tmp_path/'.hyperframes/history'
    history.mkdir(parents=True)
    (history/'keep').write_text('history')
    monkeypatch.setattr(build.subprocess,'run',lambda *a,**k:SimpleNamespace(returncode=0,stdout='',stderr=''))
    monkeypatch.setattr(build,'duration',lambda path:3.)
    monkeypatch.setattr(build,'run',lambda *args:Path(args[-1]).write_bytes(b'cover'))
    build.render({'slug':'99-test'})
    assert (live/'preview.mp3').read_bytes()==b'audio'
    assert (history/'keep').read_text()=='history'
