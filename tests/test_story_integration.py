import copy
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from app import core, procs
from app.pipeline import Pipeline
import build
from app import local_voice
import media_store
from test_app_pipeline import pipeline_env


def cfg():
    return {'engine':'elevenlabs','voice':'Alp','model':'eleven_v4','world':'uzay','title':'Sınır','slug':'99-sinir',
            'story':{'series':'bir-soru','takeaway':'Görüş sınırı duvar değil.','promise':'Duvar var mı?','payoff_scene':'son'},
            'hook_index':0,'hooks':[{'label':'Soru','text':'Bir duvar var mı?','head':['DUVAR','VAR MI?']},{'label':'Yolculuk','text':'Bir rokete bindin.','head':['ROKETE','BİNDİN']}],
            'scenes':[{'id':'ilk','beat':'hook','text':'Bir duvar var mı?','say':'Bir duvar var mı?','head':['DUVAR','VAR MI?'],'visual':'none','blocking':'sor'},
                      {'id':'son','beat':'callback','text':'Bir duvar yok.','say':'Bir duvar yok.','head':['DUVAR','YOK'],'visual':'none','blocking':'goster',
                       'support':{'kind':'diagram','model':'boundary','labels':['Görünen','Ötesi'],'alt':'Görüş sınırı'}}]}


def test_hook_selection_keeps_story_and_clears_paid_take(pipeline_env):
    data=cfg();data['voice_take']='a'*32
    path=pipeline_env/'app/draft/scenes.json';path.write_text(json.dumps(data),encoding='utf-8')
    pipe=Pipeline(pipeline_env,sync=True)
    assert pipe.select_hook(1)['ok']
    saved=pipe.status()['draft']
    assert saved['scenes'][0]['text']=='Bir rokete bindin.' and saved['hook_index']==1
    assert 'voice_take' not in saved and saved['story']==data['story']
    assert not pipe.select_hook(True)['ok']
    pipe.lock.acquire()
    try: assert pipe.select_hook(0)['message']=='meşgul'
    finally:pipe.lock.release()


def test_all_three_gemini_steps_receive_permanent_guide():
    root=Path(__file__).resolve().parent.parent
    templates=root/'app/prompts'
    texts=[core.writer_prompt('Uzay',12,[],(templates/'writer.txt').read_text(encoding='utf-8')),
           core.auditor_prompt([],(templates/'auditor.txt').read_text(encoding='utf-8')),
           core.repair_prompt([],(templates/'repair.txt').read_text(encoding='utf-8'))]
    for text in texts:
        assert '{storyguide}' not in text
        assert 'payoff_scene' in text and 'blocking' in text and 'support' in text
        assert 'örnek' in text.lower()


def test_permanent_editorial_workflow_reaches_writer_auditor_and_repair():
    root = Path(__file__).resolve().parent.parent
    prompts = root / 'app/prompts'
    generated = [
        core.writer_prompt('Bir kameranın hikâyesi', 20, [], (prompts/'writer.txt').read_text(encoding='utf-8')),
        core.auditor_prompt(['Cevabı bekletme çağrısı var.'], (prompts/'auditor.txt').read_text(encoding='utf-8')),
        core.repair_prompt(['Kelime bağı hatalı.'], (prompts/'repair.txt').read_text(encoding='utf-8')),
    ]
    for prompt in generated:
        for decision in ('Karakterin kararı', 'Dürüst merak', 'Neden ve sonuç', "Kömür'ün bakışı",
                         'İzleyicinin sorusu', 'Anlama göre ses yönetimi', 'Doğal Türkçe son geçişi',
                         'Doğrulanmış somut ayrıntı', 'Ödenen açılış'):
            assert decision in prompt
        assert 'visual_plan.animation.layers[].at_word' in prompt
        assert 'focus' in prompt
        assert 'garanti değildir' in prompt
    assert 'Cevabı bekletme çağrısı var.' in generated[1]
    assert 'son editörlük geçişi' in generated[1]
    # Positive examples must never prescribe the production labels banned by the guide.
    examples = json.loads((prompts/'story-examples.json').read_text(encoding='utf-8'))
    for example in examples:
        assert 'Açıklayıcı model' not in example['good']


def test_local_measurements_roundtrip_and_lock(pipeline_env):
    pipe=Pipeline(pipeline_env,sync=True)
    record={'slug':'99-sinir','platform':'instagram','test_id':'sinir','variant':'Soru','views':100,'viewed_3s':70,'completions':40}
    result=pipe.save_measurement(record)
    assert result['ok']
    assert pipe.measurements()['summary'][0]['completion_rate']==.4
    feedback = __import__('engagement').training_summary(pipe.measurements()['records'])
    assert 'instagram' in feedback and 'Soru' in feedback and '70.0%' in feedback
    pipe.lock.acquire()
    try: assert pipe.save_measurement(record)['message']=='meşgul'
    finally:pipe.lock.release()


def test_import_rejects_escape_and_bad_media_and_uses_opaque_name(tmp_path,monkeypatch):
    with pytest.raises(ValueError):media_store.import_media(tmp_path,'bad.exe',b'a')
    monkeypatch.setattr(media_store.subprocess,'run',lambda *a,**k:SimpleNamespace(returncode=0,stdout=b'{"streams":[{"codec_type":"video","codec_name":"png"}]}'))
    src=media_store.import_media(tmp_path,'../../outside.png',b'png-fixture')
    assert src.startswith('assets/support/') and (tmp_path/src).is_file()
    assert not (tmp_path.parent/'outside.png').exists()
    monkeypatch.setattr(media_store.subprocess,'run',lambda *a,**k:SimpleNamespace(returncode=1,stdout=b''))
    with pytest.raises(ValueError):media_store.import_media(tmp_path,'bad.png',b'invalid')
    files=list((tmp_path/'assets/support').iterdir())
    assert sorted(p.suffix for p in files)==['.json','.png']
    assert media_store.library(tmp_path)[0]['source']=='unknown'


def test_upload_rejects_disguised_media_and_unsupported_browser_codec():
    image={'streams':[{'codec_type':'video','codec_name':'png'}],'format':{'format_name':'png_pipe'}}
    assert media_store._readable_media(image,'.png')
    assert not media_store._readable_media(image,'.mp4')
    video={'streams':[{'codec_type':'video','codec_name':'h264'}],'format':{'format_name':'mov,mp4,m4a,3gp,3g2,mj2'}}
    assert media_store._readable_media(video,'.mp4')
    assert not media_store._readable_media(video,'.png')
    video['streams'][0]['codec_name']='hevc'
    assert not media_store._readable_media(video,'.mov')


def test_missing_media_stops_before_voice_request(tmp_path,monkeypatch):
    monkeypatch.setattr(build,'ROOT',tmp_path)
    data=cfg();data['scenes'][1]['support']={'kind':'image','src':'assets/missing.png','alt':'Örnek','credit':'Kaynak'}
    monkeypatch.setattr(local_voice,'synthesize',lambda *a:pytest.fail('must validate before synthesis'))
    with pytest.raises(ValueError):build.build_preview(data)
