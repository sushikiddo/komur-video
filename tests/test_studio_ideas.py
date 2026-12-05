"""Untrusted model cards and proposals never become voice calls or implicit saves."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import ideas, procs
from app.pipeline import Pipeline
import build
from test_app_pipeline import pipeline_env
from test_studio_pipeline import prepare


def card(title='Arının polen yükü'):
    return {'title':title,'summary':'Arının bacağındaki sarı yük çiçeklerden topladığı polendir.',
            'interest':'Görünen sarı yükün ne olduğunu sorar.','hook':'Bu sarı yük ne?',
            'visual':'Çiçekteki arının bacağına yakınlaşan gerçekçi görüntü.',
            'sources':[{'title':'Smithsonian','url':'https://www.si.edu/','published':'2026-11-20'}]}


def five():
    return {'cards':[card(title) for title in ('Arının polen yükü','Yanardağdaki sıcak gazlar',
            'Dünya yörüngesindeki uydu','Manyetik alanın yönü','Karanlık odadaki ışık')]}


def art():
    return {'background':'#142030','layers':[{'name':'Çanta','at_word':3,
        'paths':[{'d':'M100 100 H200 V200 H100 Z','fill':'#dce8ec'}],'move':{'y':20}}]}


def scene():
    return {'id':'a','text':'Film çantanın içinde kaldı.','say':'Film çantanın içinde kaldı.',
            'head':['ÇANTADAKİ','FİLM'],'visual':'none','blocking':'goster','tone':'ciddi',
            'emphasis':[1],'pause_after':[2],
            'support':{'kind':'animation','presentation':'scene','art':art(),'alt':'Çantadaki film.',
                       'at_word':2,'reveal_word':3,'focus':{'x':40,'y':50,'scale':1.2}},
            'sound':{'accent':'reveal','at_word':3}}


def proposal_request(action='naturalize'):
    return {'action':action,'scene_id':'a','draft':{'title':'Film','slug':'99-film','scenes':[scene()]}}


@pytest.mark.parametrize('url',['javascript:alert(1)','data:text/html,bad','file:///C:/secret','http://www.si.edu/',
    'https://127.0.0.1/x','http://192.168.1.1/','http://172.16.0.1/',
    'https://[::1]/','https://localhost/x','https://service.local/x',
    'https://' + 'test-user' + ':' + 'test-pass' + '@example.org/','https://example.com:bad/','https://example.com/%0ahello',
    'https://2130706433/x','https://127.1/x','https://0177.0.0.1/x','https://127.0.0.1\\.example.com/proof',
    'https://0x7f.0.0.1/x','https://127.0.0.01/x','https://127.0.0.1%5c.example.com/x'])
def test_sources_cannot_link_to_scripts_credentials_or_private_networks(url):
    data=card();data['sources'][0]['url']=url
    with pytest.raises(ValueError):ideas._card(data)


def test_model_cannot_claim_independently_verified_sources_or_choose_ids():
    good=ideas._card(card())
    assert good['verification']=='unverified' and len(good['id'])==32
    for extra in ({'verification':'verified'},{'id':'a'*32}):
        with pytest.raises(ValueError):ideas._card({**card(),**extra})
    data=card();data['sources'][0]['published']='yesterday'
    with pytest.raises(ValueError):ideas._card(data)


def test_naturalize_proposal_preserves_visual_content_but_removes_stale_word_links(tmp_path):
    request=proposal_request();before=copy.deepcopy(request)
    result=ideas._proposal({'text':'Film çantada korunmuştu.','why':'Aynı bilgi daha kısa söyleniyor.'},request,tmp_path)
    assert request==before and result['original_scene']==scene()
    revised=result['scene']
    assert revised['text']==revised['say']=='Film çantada korunmuştu.'
    assert revised['head']==scene()['head'] and revised['tone']=='ciddi'
    assert revised['support']['art']['layers'][0]['paths']==art()['layers'][0]['paths']
    assert revised['support']['focus']==scene()['support']['focus']
    assert not {'at_word','reveal_word'} & revised['support'].keys()
    assert 'at_word' not in revised['support']['art']['layers'][0]
    assert not {'emphasis','pause_after'} & revised.keys() and 'at_word' not in revised['sound']
    assert result['warnings'] and len(result['draft_revision'])==64


def test_unchanged_speech_keeps_existing_word_links_and_unknown_extra_fields_reject(tmp_path):
    request=proposal_request()
    output={'text':scene()['text'],'why':'Bu ifade zaten doğal.'}
    result=ideas._proposal(output,request,tmp_path)
    assert result['scene']==scene()
    with pytest.raises(ValueError):ideas._proposal({**output,'tone':'heyecanli'},request,tmp_path)
    with pytest.raises(ValueError):ideas._proposal({'text':'[unsafe] Film burada.','why':'Kısa.'},request,tmp_path)


def test_visual_suggestion_keeps_exact_speech_and_never_imports_media(tmp_path):
    request=proposal_request('visual')
    plan={'mode':'animation','prompt':'Çantanın içinde korunan film makarası.','animation':art()}
    result=ideas._proposal({'visual_plan':plan,'why':'Film çantanın içinde gösteriliyor.'},request,tmp_path)
    revised=result['scene']
    for field in ('text','say','head','tone','emphasis','pause_after','sound'):
        assert revised[field]==scene()[field]
    assert 'support' not in revised and revised['visual_plan']==plan
    assert not list(tmp_path.iterdir())


def test_generated_cards_and_favorites_persist_without_changing_draft_or_request(pipeline_env,monkeypatch):
    draft=prepare(pipeline_env);before=draft.read_bytes()
    pipe=Pipeline(pipeline_env,sync=True);calls=[]
    def fake_gemini(prompt,model,timeout,working_root=None,**kwargs):
        assert model==ideas.MODEL and working_root!=pipeline_env
        assert working_root.resolve().is_relative_to((pipeline_env/'.build').resolve())
        text=(working_root/'task.md').read_text(encoding='utf-8')
        assert '.env' in text and 'PRIVATE_FIXTURE' not in text
        calls.append(working_root)
        (working_root/'result.json').write_text(json.dumps(five()),encoding='utf-8')
        return 0,'provider private log must not surface'
    monkeypatch.setattr(procs,'run_gemini',fake_gemini)
    monkeypatch.setattr(build,'build_voice',lambda *a,**k:pytest.fail('ideas must not call voice'))
    (pipeline_env/'.env').write_text('PRIVATE_FIXTURE=not-sent',encoding='utf-8')
    assert pipe.start_ideas({'category':'science','style':'curious'})['ok']
    status=pipe.ideas_status()
    assert status['state']=='done' and len(status['cards'])==5 and status['favorites']==[]
    ident=status['cards'][0]['id']
    assert pipe.favorite_idea({'id':ident,'saved':True})['ok']
    assert Pipeline(pipeline_env,sync=True).ideas_status()['favorites'][0]['id']==ident
    assert pipe.favorite_idea({'id':ident,'saved':False})['ok']
    assert pipe.ideas_status()['favorites']==[] and draft.read_bytes()==before
    assert len(calls)==1 and not (pipeline_env/'.voice-cache').exists()


def test_failed_model_output_keeps_previous_cards_and_does_not_disclose_raw_provider_log(pipeline_env,monkeypatch):
    prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    existing={'version':1,'cards':[ideas._card(card())],'favorites':[]}
    ideas._write(pipeline_env,existing)
    monkeypatch.setattr(procs,'run_gemini',lambda *a,**k:(1,'PRIVATE_FIXTURE=secret'))
    assert pipe.start_ideas({})['ok']
    status=pipe.ideas_status()
    assert status['state']=='error' and status['cards']==existing['cards']
    assert 'PRIVATE_FIXTURE' not in status['message']
    assert pipe.lock.acquire(blocking=False)
    pipe.lock.release()


def test_malformed_store_is_never_overwritten_by_generate_or_favorite(pipeline_env,monkeypatch):
    path=pipeline_env/'.studio/ideas.json';path.parent.mkdir(exist_ok=True)
    bad=b'{"version":2,"private":"preserve"}';path.write_bytes(bad)
    pipe=Pipeline(pipeline_env,sync=True)
    monkeypatch.setattr(procs,'run_gemini',lambda *a,**k:pytest.fail('invalid store blocks provider'))
    assert pipe.start_ideas({})['ok']
    assert not pipe.favorite_idea({'id':'a'*32,'saved':True})['ok']
    assert path.read_bytes()==bad and pipe.ideas_status()['state']=='error'


def test_duplicate_topics_are_filtered_before_save(pipeline_env,monkeypatch):
    pipe=Pipeline(pipeline_env,sync=True)
    monkeypatch.setattr(pipe,'_recent_titles',lambda *a:['Arının polen yükü'])
    def fake(*a,working_root=None,**k):
        (working_root/'result.json').write_text(json.dumps(five()),encoding='utf-8');return 0,''
    monkeypatch.setattr(procs,'run_gemini',fake)
    assert pipe.start_ideas({})['ok']
    assert len(pipe.ideas_status()['cards'])==4
    assert all(c['title']!='Arının polen yükü' for c in pipe.ideas_status()['cards'])


def test_saved_and_short_exact_titles_are_also_deduplicated(pipeline_env,monkeypatch):
    pipe=Pipeline(pipeline_env,sync=True)
    stored=ideas._card(card('AI'))
    ideas._write(pipeline_env,{'version':1,'cards':[],'favorites':[stored]})
    payload=five();payload['cards'][0]['title']='AI'
    payload['cards'][1]['title']='Arının polen yükü'
    payload['cards'][2]['title']='Arının polen yükü'
    def fake(*a,working_root=None,**k):
        (working_root/'result.json').write_text(json.dumps(payload),encoding='utf-8');return 0,''
    monkeypatch.setattr(procs,'run_gemini',fake)
    assert pipe.start_ideas({})['ok']
    assert len(pipe.ideas_status()['cards'])==3
    assert pipe.ideas_status()['favorites']==[stored]


def test_assistant_is_a_proposal_without_implicit_save_or_voice(pipeline_env,monkeypatch):
    draft=prepare(pipeline_env);before=draft.read_bytes();pipe=Pipeline(pipeline_env,sync=True)
    cfg=proposal_request()['draft']
    def fake(*a,working_root=None,**k):
        (working_root/'result.json').write_text(json.dumps({'text':'Film çantada korundu.','why':'Doğal Türkçe.'}),encoding='utf-8');return 0,''
    monkeypatch.setattr(procs,'run_gemini',fake)
    monkeypatch.setattr(build,'build_voice',lambda *a,**k:pytest.fail('assistant must not call voice'))
    assert pipe.start_assistant({'action':'naturalize','draft':cfg,'scene_id':'a'})['ok']
    assert pipe.helpers.assistant['state']=='done'
    assert pipe.helpers.assistant['proposal']['scene']['text']=='Film çantada korundu.'
    assert draft.read_bytes()==before
    assert pipe._status['draft']!=cfg


def test_helper_runner_uses_isolated_directory_without_mutating_global_root(tmp_path,monkeypatch):
    original=procs.ROOT
    working=tmp_path/'helper';working.mkdir()
    seen=[]
    def run(command,**kwargs):
        seen.append((command,kwargs))
        return SimpleNamespace(returncode=0,stdout='ok',stderr='')
    monkeypatch.setattr(procs.subprocess,'run',run)
    assert procs.run_gemini('Read task.md',ideas.MODEL,30,runner=tmp_path/'runner.ps1',working_root=working)==(0,'ok')
    command,options=seen[0]
    assert options['cwd']==working and command[command.index('-Dir')+1]==str(working)
    assert command[command.index('-Model')+1]==ideas.MODEL and procs.ROOT==original


def _capture(payload,seen_prompts):
    def fake(*a,working_root=None,**k):
        seen_prompts.append((working_root/'task.md').read_text(encoding='utf-8'))
        (working_root/'result.json').write_text(json.dumps(payload),encoding='utf-8');return 0,''
    return fake


def test_site_rendered_episodes_and_open_draft_are_never_suggested_again(pipeline_env,monkeypatch):
    """Fikir bul hatası: siteden üretilen (git'e girmeyen) videolar ve açık taslak tekrar önerildi."""
    pipe=Pipeline(pipeline_env,sync=True)
    (pipeline_env/'.studio').mkdir(exist_ok=True)
    (pipeline_env/'.studio/episodes.json').write_text(json.dumps([{'slug':'21-kedi','title':'Gökten Paraşütle Kedi Atılan Ada'}]),encoding='utf-8')
    pipe._status['draft']={'title':'Karanlık odadaki ışık','scenes':[]}
    payload=five();payload['cards'][0]['title']="Borneo'da Paraşütle Atılan Kediler"
    prompts=[];monkeypatch.setattr(procs,'run_gemini',_capture(payload,prompts))
    assert pipe.start_ideas({})['ok']
    titles=[c['title'] for c in pipe.ideas_status()['cards']]
    assert "Borneo'da Paraşütle Atılan Kediler" not in titles and 'Karanlık odadaki ışık' not in titles
    assert len(titles)==3
    assert 'Gökten Paraşütle Kedi Atılan Ada' in prompts[0] and 'Karanlık odadaki ışık' in prompts[0]


def test_previously_shown_ideas_are_remembered_and_not_repeated(pipeline_env,monkeypatch):
    pipe=Pipeline(pipeline_env,sync=True)
    prompts=[];monkeypatch.setattr(procs,'run_gemini',_capture(five(),prompts))
    assert pipe.start_ideas({})['ok'] and len(pipe.ideas_status()['cards'])==5
    stored=ideas._read(pipeline_env)
    assert 'Arının polen yükü' in stored['seen']
    second=five();second['cards'][0]['title']='Yepyeni bir konu: buzdağının altı'
    monkeypatch.setattr(procs,'run_gemini',_capture(second,prompts))
    assert pipe.start_ideas({})['ok']
    assert [c['title'] for c in pipe.ideas_status()['cards']]==['Yepyeni bir konu: buzdağının altı']
    assert 'Manyetik alanın yönü' in prompts[1]


def test_store_without_seen_history_is_still_valid():
    old={'version':1,'cards':[],'favorites':[]}
    assert ideas.validate_store(old)==old and ideas.validate_store({**old,'seen':['X']})['seen']==['X']
    with pytest.raises(ValueError):ideas.validate_store({**old,'seen':[1]})
