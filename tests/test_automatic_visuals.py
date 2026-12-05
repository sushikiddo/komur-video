import base64
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import production
import scene_art
import supporting
import visuals
from test_composition_preview import config
from test_app_pipeline import pipeline_env

PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+afo0AAAAASUVORK5CYII=')


def art():
    return {'background':'#dce8ec','layers':[
        {'name':'Dağ','paths':[{'d':'M0 600L470 100L940 600Z','fill':'#435d6b'}]},
        {'name':'Kül','paths':[{'d':'M430 180C200 0 800 0 510 180Z','fill':'#607782'}],'move':{'y':-90,'scale':1.2},'appear':.1}]}


def planned(mode='realistic'):
    cfg=config()
    for scene in cfg['scenes']:
        scene['visual_plan']={'mode':mode,'prompt':'Dağın kraterinden yükselen kül bulutu.', 'animation':art()}
        scene['layout']='sinema'  # yeni gerçekçi resim yalnız sinema sahnesine üretilir
    return cfg


@pytest.fixture
def importer(monkeypatch):
    def probe(*args,**kwargs):
        return SimpleNamespace(returncode=0,stdout=json.dumps({'streams':[{'codec_type':'video','codec_name':'png'}]}))
    monkeypatch.setattr(visuals.media_store.subprocess,'run',probe)


def test_generated_images_are_imported_once_cached_and_keep_the_voice(tmp_path,monkeypatch,importer):
    calls=[]
    monkeypatch.setattr(visuals,'generate',lambda root,prompt:calls.append(prompt) or PNG)
    cfg=planned();before=copy.deepcopy(cfg);cfg['voice_take']='kept'
    assert not visuals.prepare(tmp_path,cfg)
    assert len(calls)==1 and cfg['voice_take']=='kept'
    assert all(s['support']['kind']=='image' for s in cfg['scenes'])
    assert [s['say'] for s in cfg['scenes']]==[s['say'] for s in before['scenes']]
    again=copy.deepcopy(before);visuals.prepare(tmp_path,again)
    assert len(calls)==1
    assert cfg['scenes'][0]['support']['src']==again['scenes'][0]['support']['src']
    assert not supporting.validate(cfg,root=tmp_path)


def test_unavailable_image_service_uses_topic_animation_without_blind_retry(tmp_path,monkeypatch):
    calls=[]
    def unavailable(*args):calls.append(1);raise ValueError('quota')
    monkeypatch.setattr(visuals,'generate',unavailable)
    cfg=planned();warnings=visuals.prepare(tmp_path,cfg)
    assert len(calls)==1 and len(warnings)==2
    assert all(s['support']['art']==art() for s in cfg['scenes'])
    visuals.prepare(tmp_path,cfg)
    assert len(calls)==1 and not supporting.validate(cfg,root=tmp_path)
    scene={**cfg['scenes'][0],'start':0,'dur':5,'speech':4}
    assert 'art-layer-1' in supporting.markup(scene)
    assert '"y": -90' in supporting.animation(scene)
    assert 'AÇIKLAYICI MODEL' not in supporting.markup(scene)


def test_animation_mode_never_calls_image_or_voice_services(tmp_path,monkeypatch):
    monkeypatch.setattr(visuals,'generate',lambda *args:pytest.fail('No external image generation for animation'))
    cfg=planned('animation')
    assert not visuals.prepare(tmp_path,cfg)
    assert all(s['support']['kind']=='animation' for s in cfg['scenes'])


def test_orbit_motion_uses_the_planet_center_instead_of_a_straight_fall():
    a=art();a['layers'][1].update(origin=[470,370],move={'rotate':65})
    assert not scene_art.validate(a)
    script=scene_art.animation(a,'#shot',0,5)
    assert '470 370' in script and '"rotation": 65' in script
    a['layers'][1]['origin']=[float('inf'),370]
    assert scene_art.validate(a)


def test_user_media_is_preserved_and_plan_edits_invalidate_generated_images(tmp_path,monkeypatch,importer):
    calls=[];monkeypatch.setattr(visuals,'generate',lambda *args:calls.append(1) or PNG)
    cfg=planned();visuals.prepare(tmp_path,cfg)
    cfg['scenes'][0]['visual_plan']['prompt']='Dağın yamacındaki fotoğrafçı ve kül bulutu.'
    explicit={'kind':'video','src':'assets/user.mp4','alt':'Kullanıcının kaydı'}
    cfg['scenes'][1]['support']=copy.deepcopy(explicit)
    visuals.prepare(tmp_path,cfg)
    assert len(calls)==2 and cfg['scenes'][1]['support']==explicit


@pytest.mark.parametrize('edit',[
    lambda a:a.update(background='url(https://evil.invalid)'),
    lambda a:a['layers'][0]['paths'][0].update(d='M0 0\"><script>alert(1)</script>'),
    lambda a:a['layers'][0]['paths'][0].update(fill='red" onload="x'),
    lambda a:a['layers'][0].update(move={'y':float('nan')}),
    lambda a:a['layers'][0].update(html='<image href="file://secret"/>'),
    lambda a:a['layers'][0].update(appear=True),
])
def test_untrusted_drawings_are_rejected_before_rendering(edit):
    a=art();edit(a)
    assert scene_art.validate(a)
    with pytest.raises(ValueError):scene_art.markup(a)


def test_busy_producer_cannot_start_a_second_visual_worker(tmp_path,monkeypatch):
    stream=production._lock(tmp_path)
    try:
        monkeypatch.setattr(visuals,'generate',lambda *args:pytest.fail('busy'))
        with pytest.raises(ValueError,match='üretim'):visuals.prepare(tmp_path,planned())
    finally:production._unlock(stream)


def test_image_worker_uses_isolated_output_and_does_not_inherit_api_keys(tmp_path,monkeypatch):
    monkeypatch.setenv('PRIVATE_API_KEY','do-not-forward')
    brain=tmp_path/'agy-brain'
    monkeypatch.setenv('AGY_BRAIN_ROOT',str(brain))
    monkeypatch.setattr(visuals.shutil,'which',lambda name:'agy' if name=='agy' else None)
    def run(args,**kwargs):
        assert kwargs['timeout']==300 and 'PRIVATE_API_KEY' not in kwargs['env']
        assert '--dangerously-skip-permissions' in args and '--model' in args
        workspace=Path(kwargs['cwd'])
        assert workspace.is_relative_to(tmp_path/'.build/visual-workers')
        session='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
        folder=brain/session;folder.mkdir(parents=True)
        out_img=folder/'generated.png'
        out_img.write_bytes(PNG)
        return SimpleNamespace(returncode=0,stdout=json.dumps({'path':str(out_img)}))
    monkeypatch.setattr(visuals.subprocess,'run',run)
    assert visuals.generate(tmp_path,'a bee')==PNG


def test_generation_guidance_requires_concrete_topic_specific_fallbacks():
    text=(Path(__file__).parents[1]/'app/prompts/story-guide.md').read_text(encoding='utf-8')
    assert 'visual_plan zorunlu' in text and 'üstteki üçgen' in text.lower()


def test_new_drafts_require_plans_but_real_local_media_is_allowed():
    cfg=config()
    assert len(visuals.required_plans(cfg))==2
    cfg['scenes'][0]['support']={'kind':'image','src':'assets/photo.png'}
    assert len(visuals.required_plans(cfg))==1
    assert not visuals.required_plans(planned())


def test_image_worker_cannot_adopt_another_sessions_image(tmp_path,monkeypatch):
    brain=tmp_path/'agy-brain'
    monkeypatch.setenv('AGY_BRAIN_ROOT',str(brain))
    monkeypatch.setattr(visuals.shutil,'which',lambda name:'agy' if name=='agy' else None)
    outside=tmp_path/'outside.png';outside.write_bytes(PNG)
    monkeypatch.setattr(visuals.subprocess,'run',lambda *args,**kwargs:SimpleNamespace(returncode=0,
        stdout=json.dumps({'path':str(outside)})))
    with pytest.raises(ValueError,match='Antigravity'):visuals.generate(tmp_path,'a bee')


def test_gemini_write_flow_prepares_visuals_before_draft_is_ready(pipeline_env,monkeypatch):
    from app import procs
    from app.pipeline import Pipeline
    draft=pipeline_env/'app/draft/scenes.json';calls=[]
    def gemini(*args,**kwargs):
        calls.append(kwargs['model'])
        draft.write_text(json.dumps(planned('animation')),encoding='utf-8')
        return 0,''
    monkeypatch.setattr(procs,'run_gemini',gemini)
    monkeypatch.setattr(visuals,'generate',lambda *args:pytest.fail('Animation does not call image generation'))
    pipe=Pipeline(pipeline_env,sync=True)
    assert pipe.start_write('Yanardağ ve yükselen kül')
    result=pipe.status()
    assert result['state']=='ready' and not result['errors']
    assert calls==['gemini-4-hydrogen-medium','gemini-4-neon-medium']
    assert all(s['support']['kind']=='animation' for s in result['draft']['scenes'])
    assert all(s['support']['kind']=='animation' for s in json.loads(draft.read_text(encoding='utf-8'))['scenes'])


def test_visual_plan_requirement_uses_existing_repair_step(pipeline_env,monkeypatch):
    from app import procs
    from app.pipeline import Pipeline
    draft=pipeline_env/'app/draft/scenes.json';calls=[]
    def gemini(*args,**kwargs):
        calls.append(kwargs['model'])
        draft.write_text(json.dumps(config() if len(calls)==1 else planned('animation')),encoding='utf-8')
        return 0,''
    def check(path,**kwargs):
        assert kwargs['require_visual_plan']
        errors=visuals.required_plans(json.loads(Path(path).read_text(encoding='utf-8')))
        return {'ok':not errors,'errors':errors,'warnings':[]}
    monkeypatch.setattr(procs,'run_gemini',gemini);monkeypatch.setattr(procs,'run_check',check)
    pipe=Pipeline(pipeline_env,sync=True);pipe.start_write('Yanardağ')
    assert pipe.status()['state']=='ready' and not pipe.status()['errors']
    assert calls==['gemini-4-hydrogen-medium','gemini-4-hydrogen-medium','gemini-4-neon-medium']
