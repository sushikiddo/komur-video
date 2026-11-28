import json
from pathlib import Path
import pytest
import production


def cfg():
    return {'slug':'15-test','engine':'elevenlabs','voice':'alp','model':'eleven_v4',
            'scenes':[{'id':'one','head':['A','B'],'visual':'none','text':'Bir örnek.','say':'Bir örnek.'}]}


def test_checkpoint_reuses_only_matching_input_and_intact_artifact(tmp_path):
    artifact=tmp_path/'voice.m4a';artifact.write_bytes(b'voice')
    with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
        job.begin('voice');job.complete('voice',[artifact],{'take':'a'*32})
    assert production.status(tmp_path)['state']=='interrupted'
    with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
        assert job.valid('voice')
        artifact.write_bytes(b'changed')
        assert not job.valid('voice')
    changed=cfg();changed['scenes'][0]['text']='Başka.'
    with production.Run(tmp_path,changed,out=tmp_path/'out') as job:
        assert not job.valid('voice')


def test_cancel_is_durable_and_never_marks_job_complete(tmp_path):
    with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
        job.begin('compose')
        assert production.cancel(tmp_path)['ok']
        with pytest.raises(production.Cancelled):job.check_cancel()
    assert production.status(tmp_path)['state']=='cancelled'


def test_only_one_producer_and_restart_status_are_safe(tmp_path):
    with production.Run(tmp_path,cfg(),out=tmp_path/'out') as first:
        first.begin('compose')
        assert production.status(tmp_path)['state']=='running'
        with pytest.raises(ValueError,match='üretim'):production.Run(tmp_path,cfg(),out=tmp_path/'out').__enter__()
    assert production.status(tmp_path)['can_resume']


def test_uncertain_paid_voice_is_not_automatically_retried(tmp_path):
    with pytest.raises(RuntimeError):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
            job.begin('voice',spend_possible=True)
            raise RuntimeError('connection lost')
    with pytest.raises(ValueError,match='ses'):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out'):pass
    # A real existing provider take makes a later retry safe; caller selects it explicitly.
    import build,voice_cache
    def generated(path):
        path.write_bytes(b'cached whole-script audio')
        return [{'w':'Bir','s':0,'e':.5},{'w':'örnek.','s':.5,'e':1}]
    ident,_,_=voice_cache.obtain(tmp_path/'.voice-cache',build.voice_request(cfg()),generated)
    chosen=cfg();chosen['voice_take']=ident
    with production.Run(tmp_path,chosen,out=tmp_path/'out',cached=True) as job:
        assert not job.valid('voice')


def test_cost_uses_exact_request_and_never_reports_a_fictional_quota(tmp_path):
    info=production.cost(tmp_path,cfg())
    assert info['characters']>0 and not info['cached'] and info['will_generate']
    assert info['quota']['remaining'] is None and info['quota']['state']=='unknown'
    assert 'api_key' not in json.dumps(info)


def test_completed_output_approval_requires_matching_hash_and_real_user_checks(tmp_path):
    output=tmp_path/'out.mp4';output.write_bytes(b'video')
    with production.Run(tmp_path,cfg(),out=tmp_path) as job:
        job.complete('encode',[output]);job.finish()
    assert production.status(tmp_path)['state']=='done'
    assert not production.status(tmp_path)['can_resume']


def test_uncertain_request_survives_a_different_job_and_matching_cache_flag_is_not_evidence(tmp_path):
    first=cfg()
    with pytest.raises(RuntimeError):
        with production.Run(tmp_path,first,out=tmp_path/'out') as job:
            job.begin('voice',spend_possible=True)
            raise RuntimeError('provider result unknown')
    second=cfg();second['scenes'][0].update(text='Başka istek.',say='Başka istek.')
    with production.Run(tmp_path,second,out=tmp_path/'out') as job:
        job.begin('compose')
    with pytest.raises(ValueError,match='ses'):
        with production.Run(tmp_path,first,out=tmp_path/'out',cached=True):
            pytest.fail('must not pay for A again after B replaced the visible journal')


def test_successful_verified_voice_step_clears_uncertainty(tmp_path):
    artifact=tmp_path/'voice.m4a';artifact.write_bytes(b'completed')
    with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
        job.begin('voice',spend_possible=True)
        job.complete('voice',[artifact])
    with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
        assert job.valid('voice')


@pytest.mark.parametrize('bad',[[],{}, {'version':1,'uncertain':[]},
    {'version':1,'uncertain':{'bad-key':{'job_id':'a'*32,'started':1}}}])
def test_malformed_uncertainty_ledger_fails_closed(tmp_path,bad):
    folder=tmp_path/'.studio';folder.mkdir()
    (folder/'voice-requests.json').write_text(json.dumps(bad),encoding='utf-8')
    with pytest.raises(ValueError):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out'):pass
    assert not production.status(tmp_path)['can_resume']


@pytest.mark.parametrize('bad',[[],{}, {'id':'../../escape'}, {'steps':[]}])
def test_malformed_job_journal_fails_closed_without_replacement(tmp_path,bad):
    folder=tmp_path/'.studio';folder.mkdir()
    path=folder/'job.json';original=json.dumps(bad);path.write_text(original,encoding='utf-8')
    with pytest.raises(ValueError):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out'):pass
    assert path.read_text(encoding='utf-8')==original
    assert production.status(tmp_path)['state']=='error'


@pytest.mark.parametrize('relative',[
    'worlds/gece.py','tools/safe_zone.js','tools/fetch_fonts.py','package.json',
    'package-lock.json','hyperframes.json','assets/fonts/anton-latin.woff2',
    'assets/vendor/gsap-3.15.0.min.js','assets/sfx/pop.mp3',
    'assets/music/chosen.mp3','assets/bg/rocket-1.png'])
def test_fingerprint_changes_when_render_source_dependency_changes(tmp_path,relative):
    source=tmp_path/relative;source.parent.mkdir(parents=True,exist_ok=True);source.write_bytes(b'original')
    data=cfg();data['music']={'mood':'calm','id':'chosen'};data['scenes'][0]['bg']='rocket'
    before=production.fingerprint(tmp_path,data)
    source.write_bytes(b'replaced input')
    assert production.fingerprint(tmp_path,data)!=before


def test_unrelated_cache_and_generated_outputs_do_not_change_fingerprint(tmp_path):
    data=cfg();data['music']={'mood':'calm','id':'chosen'};data['scenes'][0]['bg']='rocket'
    before=production.fingerprint(tmp_path,data)
    for relative in ['assets/voice.m4a','index.html','.studio/work/job/rendered.mp4',
                     '.voice-cache/unrelated/raw.mp3','assets/music/unrelated.mp3','assets/bg/unrelated-1.png']:
        file=tmp_path/relative;file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(b'generated or unrelated')
    assert production.fingerprint(tmp_path,data)==before


def test_malformed_cached_take_cannot_clear_a_durable_uncertain_request(tmp_path):
    import build,voice_cache
    with pytest.raises(RuntimeError):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
            job.begin('voice',spend_possible=True)
            raise RuntimeError('lost response')
    key=voice_cache.request_key(build.voice_request(cfg()))
    folder=tmp_path/'.voice-cache'/key/('b'*32);folder.mkdir(parents=True)
    (folder/'raw.mp3').write_bytes(b'cached')
    (folder/'take.json').write_text('{}',encoding='utf-8')
    (folder/'words.json').write_text('[]',encoding='utf-8')
    with pytest.raises(ValueError,match='ses'):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out',cached=True):pass
    assert key in json.loads((tmp_path/'.studio/voice-requests.json').read_text(encoding='utf-8'))['uncertain']


def test_empty_voice_completion_never_marks_a_reusable_step(tmp_path):
    with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
        job.begin('voice',spend_possible=True)
        with pytest.raises(ValueError):job.complete('voice',[])
        assert not job.valid('voice')


def test_other_successful_voice_does_not_clear_previous_uncertain_request(tmp_path):
    with pytest.raises(RuntimeError):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
            job.begin('voice',spend_possible=True)
            raise RuntimeError('lost response')
    other=cfg();other['scenes'][0].update(text='Başka.',say='Başka.')
    artifact=tmp_path/'other.m4a';artifact.write_bytes(b'complete voice')
    with production.Run(tmp_path,other,out=tmp_path/'out') as job:
        job.begin('voice',spend_possible=True);job.complete('voice',[artifact])
    with pytest.raises(ValueError,match='ses'):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out'):pass


def test_valid_cached_take_in_the_written_format_clears_uncertainty(tmp_path):
    import build,voice_cache
    with pytest.raises(RuntimeError):
        with production.Run(tmp_path,cfg(),out=tmp_path/'out') as job:
            job.begin('voice',spend_possible=True)
            raise RuntimeError('lost response')
    key=voice_cache.request_key(build.voice_request(cfg()))
    folder=tmp_path/'.voice-cache'/key/('b'*32);folder.mkdir(parents=True)
    (folder/'raw.mp3').write_bytes(b'cached')
    (folder/'take.json').write_text('{}',encoding='utf-8')
    words=[{'w':'Bir','s':0.1,'e':0.4},{'w':'örnek.','s':0.5,'e':1.0}]
    (folder/'words.json').write_text(json.dumps(words),encoding='utf-8')
    with production.Run(tmp_path,cfg(),out=tmp_path/'out',cached=True):pass
    assert key not in json.loads((tmp_path/'.studio/voice-requests.json').read_text(encoding='utf-8'))['uncertain']
