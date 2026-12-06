"""Real localhost boundaries for idea discovery and review-only scene helpers."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import threading
import time

import pytest

from app import procs
import build
import draft_store
from test_app_pipeline import pipeline_env
from test_final_server import served_final, request, decoded, snapshot


def cards():
    titles=[
        'Arıların polen yükü','Yanardağın kül bulutu','Uyduların Dünya yörüngesi',
        'Fotoğrafçının koruduğu film','Mıknatısın demir çekimi','Buzul altındaki göl',
        'Çölde unutulan gemi','Kayıp telgraf şifresi','Kutup fenerinin sırrı',
        'Saat kulesinin hatası','Maden ocağındaki yankı','Köprü halatının sesi',
    ]
    return [{'title':title,'summary':'Konuyu somut bir olayla anlatır.',
             'interest':'Günlük tahmin ile gözlenen sonuç arasındaki fark.',
             'hook':title+' nasıl açıklanır?', 'visual':'Konuyla ilgili nesnenin eylemi.',
             'score':8,'score_reason':'Güçlü merak kancası ve somut görsel karşılık.',
             'sources':[{'title':'NASA açıklaması','url':'https://www.nasa.gov/','published':'2026-11-01'}]}
            for title in titles]


def forbid_voice(monkeypatch):
    def forbidden(*args,**kwargs):pytest.fail('Idea discovery and proposals must not request voice')
    monkeypatch.setattr(build,'build_voice',forbidden)
    monkeypatch.setattr(procs,'run_preview',forbidden)
    monkeypatch.setattr(procs,'run_render',forbidden)


def runner(monkeypatch,result):
    calls=[]
    def generate(short_prompt,model,timeout,working_root=None,**kwargs):
        assert model=='gemini-4-hydrogen-medium'
        assert working_root is not None and Path(working_root).parts[-2]=='studio-assistant'
        assert (Path(working_root)/'task.md').is_file()
        calls.append(Path(working_root))
        (Path(working_root)/'result.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
        return 0,'provider output is never a browser response'
    monkeypatch.setattr(procs,'run_gemini',generate)
    return calls


def post(served,path,data):
    return decoded(request(served,path,method='POST',data=data))


def test_idea_generation_and_favorites_never_replace_draft_or_start_voice(served_final,monkeypatch):
    pipe,_=served_final
    forbid_voice(monkeypatch)
    calls=runner(monkeypatch,{'cards':cards()})
    before=snapshot(served_final)
    draft_file=pipe.draft_dir/'scenes.json'
    original=draft_file.read_bytes()
    original_idea=pipe.last_idea
    assert post(served_final,'/api/ideas/generate',{'category':'science','style':'curious','topic':'Gözlenebilir olaylar'})[0]==200
    status=snapshot(served_final)
    assert status['ideas']['state']=='done' and len(status['ideas']['cards'])==8
    assert len(calls)==1
    assert status['draft']==before['draft'] and status['draft_revision']==before['draft_revision']
    assert draft_file.read_bytes()==original and pipe.last_idea==original_idea
    assert not (pipe.root/'.voice-cache').exists()
    chosen=status['ideas']['cards'][0]
    assert chosen['verification']=='unverified'
    assert post(served_final,'/api/ideas/favorite',{'id':chosen['id'],'saved':True})[0]==200
    assert decoded(request(served_final,'/api/ideas'))[1]['favorites']==[chosen]
    # Reopening the app reads the same saved card, never creates a new generation.
    from app.pipeline import Pipeline
    reopened=Pipeline(pipe.root,sync=True)
    assert reopened.ideas_status()['favorites']==[chosen] and len(calls)==1
    assert post(served_final,'/api/ideas/favorite',{'id':chosen['id'],'saved':False})[0]==200
    assert snapshot(served_final)['ideas']['favorites']==[]
    assert draft_file.read_bytes()==original


def test_scene_assistant_returns_reviewable_proposal_without_saving_it(served_final,monkeypatch):
    pipe,_=served_final
    forbid_voice(monkeypatch)
    runner(monkeypatch,{'text':'Duvar yok.','why':'Gereksiz başlangıç sözcüğü çıkarıldı.'})
    initial=snapshot(served_final)
    working=copy.deepcopy(initial['draft'])
    original=working['scenes'][1]
    original.update(emphasis=[3],pause_after=[3])
    original['support'].update(at_word=2,reveal_word=3)
    disk=(pipe.draft_dir/'scenes.json').read_bytes()
    assert post(served_final,'/api/assistant',{'action':'naturalize','draft':working,'scene_id':'son'})[0]==200
    after=snapshot(served_final)
    assert after['assistant']['state']=='done'
    proposal=after['assistant']['proposal']
    assert proposal['original_scene']==original
    assert proposal['draft_revision']==draft_store.revision_of(working)
    assert proposal['scene']['text']==proposal['scene']['say']=='Duvar yok.'
    assert not {'emphasis','pause_after'} & proposal['scene'].keys()
    assert not {'at_word','reveal_word'} & proposal['scene']['support'].keys()
    assert proposal['scene']['support']['labels']==original['support']['labels']
    assert after['draft']==initial['draft'] and after['draft_revision']==initial['draft_revision']
    assert (pipe.draft_dir/'scenes.json').read_bytes()==disk


def test_new_helper_routes_keep_local_host_origin_and_json_guards(served_final,monkeypatch):
    monkeypatch.setattr(procs,'run_gemini',lambda *a,**k:pytest.fail('Rejected request must not call Gemini'))
    for path,data in [('/api/ideas/generate',{}),('/api/ideas/favorite',{'id':'a'*32,'saved':True}),
                      ('/api/assistant',{})]:
        assert request(served_final,path,method='POST',data=data,headers={'Origin':'https://attacker.example'})[0]==403
        assert request(served_final,path,method='POST',raw=b'{}',headers={'Content-Type':'text/plain'})[0]==415
    assert request(served_final,'/api/ideas',headers={'Host':'attacker.example'})[0]==403
    assert post(served_final,'/api/ideas/favorite',{'id':'a'*32,'saved':'yes'})[0]==400


def test_workflow_script_is_served_but_private_helper_files_are_not(served_final):
    pipe,_=served_final
    code,headers,body=request(served_final,'/static/workflow.js')
    assert code==200 and 'javascript' in headers['Content-Type'] and len(body)>100
    folder=pipe.root/'.build/studio-assistant/private-test'
    folder.mkdir(parents=True)
    (folder/'result.json').write_text('{"private":"helper only"}',encoding='utf-8')
    for path in ('/static/workflow.js/../server.py','/static/%2e%2e/server.py',
                 '/.build/studio-assistant/private-test/result.json','/app/ideas.py','/static/unknown.js'):
        assert request(served_final,path)[0]==404,path


@pytest.mark.parametrize('url',['javascript:alert(1)','data:text/html,hello','file:///C:/Windows/win.ini',
                               'http://127.0.0.1:8765/api/status','https://user:secret@example.org/',
                               'https://127.0.0.1\\.example.com/proof'])
def test_generated_unsafe_citation_cannot_replace_valid_saved_ideas(served_final,monkeypatch,url):
    runner(monkeypatch,{'cards':cards()})
    assert post(served_final,'/api/ideas/generate',{})[0]==200
    previous=snapshot(served_final)['ideas']['cards']
    bad=cards();bad[0]['sources'][0]['url']=url
    runner(monkeypatch,{'cards':bad})
    assert post(served_final,'/api/ideas/generate',{})[0]==200  # worker accepted, output rejected
    state=snapshot(served_final)['ideas']
    assert state['state']=='error' and state['cards']==previous


def test_inflight_helper_blocks_all_producers_and_releases_both_locks(served_final,monkeypatch):
    pipe,_=served_final
    forbid_voice(monkeypatch)
    entered=threading.Event();release=threading.Event()
    def generate(short_prompt,model,timeout,working_root=None,**kwargs):
        entered.set()
        assert release.wait(5),'Test did not release helper'
        (Path(working_root)/'result.json').write_text(json.dumps({'cards':cards()}),encoding='utf-8')
        return 0,''
    monkeypatch.setattr(procs,'run_gemini',generate)
    pipe.sync=False
    before=snapshot(served_final)
    try:
        assert post(served_final,'/api/ideas/generate',{})[0]==200
        assert entered.wait(2)
        assert snapshot(served_final)['ideas']['state']=='running'
        for path,body in [('/api/render',{}),('/api/preview',{}),('/api/write',{'idea':'Yeni fikir'}),
                          ('/api/save',{'scenes':before['draft'],'base_revision':before['draft_revision']}),
                          ('/api/ideas/favorite',{'id':'a'*32,'saved':True}),('/api/ideas/generate',{})]:
            assert post(served_final,path,body)[0]==409,path
        assert snapshot(served_final)['draft']==before['draft']
    finally:release.set()
    deadline=time.monotonic()+3
    while time.monotonic()<deadline and pipe.helpers.job['state']=='running':time.sleep(.01)
    assert pipe.helpers.job['state']=='done'
    import production
    assert not production.busy(pipe.root)
    assert post(served_final,'/api/ideas/favorite',{'id':pipe.ideas_status()['cards'][0]['id'],'saved':True})[0]==200


def test_provider_failure_does_not_echo_private_output_or_leave_busy_state(served_final,monkeypatch):
    pipe,_=served_final
    before=snapshot(served_final)
    monkeypatch.setattr(procs,'run_gemini',lambda *a,**k:(1,'PRIVATE_FIXTURE=never-show-this provider transcript'))
    assert post(served_final,'/api/ideas/generate',{})[0]==200
    after=snapshot(served_final)
    assert after['ideas']['state']=='error'
    assert 'PRIVATE_FIXTURE' not in json.dumps(after)
    assert after['draft']==before['draft'] and after['state']==before['state']
    assert pipe.lock.acquire(blocking=False)
    pipe.lock.release()
