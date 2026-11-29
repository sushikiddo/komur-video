import json
from pathlib import Path
import subprocess

import pytest

import production
from test_production import cfg


def test_failed_check_is_durable_and_keeps_completed_voice_and_compose(tmp_path):
    voice=tmp_path/'voice.m4a';voice.write_bytes(b'completed voice')
    page=tmp_path/'index.html';page.write_text('completed composition')
    with pytest.raises(ValueError,match='text_occluded'):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
            job.begin('voice');job.complete('voice',[voice])
            job.begin('compose');job.complete('compose',[page])
            job.begin('check')
            raise ValueError('HyperFrames kompozisyon kontrolü başarısız: text_occluded: long title')
    saved=json.loads((tmp_path/'.studio/job.json').read_text())
    assert saved['steps']['check']['state']=='error'
    status=production.status(tmp_path)
    assert status['state']=='error' and status['can_resume']
    assert {s['id']:s['state'] for s in status['steps']}=={
        'voice':'done','compose':'done','check':'error','encode':'pending','package':'pending'}
    assert 'örtüşüyor' in status['message']
    with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
        assert job.valid('voice') and job.valid('compose') and not job.valid('check')
        job.begin('check')
        assert production.status(tmp_path)['steps'][2]['state']=='running'


@pytest.mark.parametrize('state',['error','cancelled','running'])
def test_legacy_abandoned_running_step_is_reported_as_stopped_without_rewriting(tmp_path,state):
    with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:job.begin('check')
    path=tmp_path/'.studio/job.json'
    data=json.loads(path.read_text());data['state']=state;data['steps']['check']['state']='running'
    production.atomic_json(path,data);before=path.read_bytes()
    status=production.status(tmp_path)
    assert status['steps'][2]['state']==('interrupted' if state=='running' else state)
    assert path.read_bytes()==before and status['can_resume']


def test_failure_message_does_not_persist_arbitrary_provider_output(tmp_path):
    with pytest.raises(RuntimeError):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
            job.begin('encode')
            raise RuntimeError('PRIVATE_PROVIDER_DETAILS')
    status=production.status(tmp_path)
    assert 'Video oluşturma' in status['message']
    assert 'PRIVATE_PROVIDER_DETAILS' not in status['message']


@pytest.mark.parametrize('detail',['Render durdu: text_occluded: BAŞLIK',''])
def test_browser_job_progress_keeps_precise_failure_or_uses_restart_fallback(detail):
    source=(Path(__file__).resolve().parent.parent/'app/static/release.js').read_text(encoding='utf-8')
    function=source.split('  function renderJob(){',1)[1].split("  $('btnCancelJob').onclick=",1)[0]
    fixture={'detail':detail,'fallback':'Başlık veya altyazı görselin altında kalıyor.'}
    program='''const fixture=JSON.parse(process.argv[1]);
const nodes={}; const $=id=>nodes[id]??=( {textContent:id==='message'?fixture.detail:'',classList:{toggle(){}}} );
const st={message:fixture.detail}; const put=(id,text)=>$(id).textContent=text;
const studio=()=>({job:{state:'error',phase:'check',can_resume:true,message:fixture.fallback,
steps:[{id:'voice',state:'done'},{id:'compose',state:'done'},{id:'check',state:'error'},{id:'encode',state:'pending'},{id:'package',state:'pending'}]}});
function renderJob(){'''+function+'''
renderJob();process.stdout.write(JSON.stringify({message:$('message').textContent,progress:$('jobProgress').textContent,log:$('log').textContent}));'''
    result=json.loads(subprocess.check_output(['node','-e',program,json.dumps(fixture)],text=True))
    assert result['message']==(detail or fixture['fallback'])
    assert result['progress']=='2/5 adım · Görsel kontrol · durduruldu'
    assert '✕ Görsel kontrol · Durduruldu' in result['log']
    assert 'check · running' not in result['log']
