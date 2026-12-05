import copy,json
from pathlib import Path
import pytest
import build,delivery,production
import output_layout
from test_composition_preview import config


def test_failed_encode_resumes_without_regenerating_voice(tmp_path,monkeypatch):
    monkeypatch.setattr(build,'ROOT',tmp_path);monkeypatch.setattr(build,'TMP',tmp_path/'.build')
    monkeypatch.setattr(build,'ASSETS',tmp_path/'assets');build.ASSETS.mkdir()
    monkeypatch.setenv('KOMUR_OUT',str(tmp_path/'out'))
    cfg=config();cfg['delivery']={'clean':False,'platform':'universal'}
    (tmp_path/'scenes.json').write_text(json.dumps(cfg))
    calls={'voice':0,'check':0,'render':0}
    def voice(data,**kwargs):
        calls['voice']+=1
        timed,total=__import__('composition_preview').timed_draft(data)
        data.update(timed);(build.ASSETS/'voice.m4a').write_bytes(b'voice')
        return total
    def hf(args,cwd=None):
        calls[args[0]]+=1
        if args[0]=='render':
            if calls['render']==1:raise ValueError('encode failed')
            Path(args[-1]).write_bytes(b'encoded video')
    monkeypatch.setattr(build,'build_voice_whole',voice)
    monkeypatch.setattr(build,'_hyperframes',hf,raising=False)
    monkeypatch.setattr(build,'run',lambda *args:Path(args[-1]).write_bytes(b'png'))
    monkeypatch.setattr(delivery,'inspect',lambda *args:{'ok':True,'errors':[],'warnings':[]})
    with pytest.raises(ValueError,match='encode'):build.produce(copy.deepcopy(cfg))
    assert production.status(tmp_path)['can_resume']
    result=build.produce(copy.deepcopy(cfg))
    assert result['ok'] and calls=={'voice':1,'check':1,'render':2}
    assert production.status(tmp_path)['state']=='done'
    assert not output_layout.destination(tmp_path/'out',f'{cfg["slug"]}.srt').exists()
    assert not output_layout.destination(tmp_path/'out',f'{cfg["slug"]}-universal-paket.zip').exists()
    assert all(output_layout.is_final(p.name) for p in (tmp_path/'out').iterdir())


def _bg_setup(tmp_path,monkeypatch,*,clean,old_journal=False):
    import bgart
    monkeypatch.setattr(build,'ROOT',tmp_path);monkeypatch.setattr(build,'TMP',tmp_path/'.build')
    monkeypatch.setattr(build,'ASSETS',tmp_path/'assets');build.ASSETS.mkdir()
    monkeypatch.setenv('KOMUR_OUT',str(tmp_path/'out'))
    cfg=config();cfg['delivery']={'clean':clean,'platform':'universal'};cfg['scenes'][0]['bg']='rocket'
    (tmp_path/'scenes.json').write_text(json.dumps(cfg))
    def fetch(query,slug,run,root):
        folder=root/bgart.BG_DIR;folder.mkdir(parents=True,exist_ok=True)
        files=[folder/f'{slug}-{i}.png' for i in range(3)]
        for f in files:f.write_bytes(b'icon')
        return files
    monkeypatch.setattr(bgart,'_fetch',fetch);monkeypatch.setattr(bgart,'fill_ratio',lambda p,run=None:.2)
    calls={'voice':0,'check':0,'render':0,'clean_art':[]}
    def voice(data,**kwargs):
        calls['voice']+=1
        timed,total=__import__('composition_preview').timed_draft(data)
        data.update(timed);(build.ASSETS/'voice.m4a').write_bytes(b'voice')
        if old_journal:  # timed.json written before icons were fetched ahead of the voice step
            for scene in data['scenes']:scene.pop('_bgart',None)
        return total
    real_html=build.build_html
    def html(data,total,**kwargs):
        if kwargs.get('output_root'):calls['clean_art'].append('_bgart' in data['scenes'][0])
        return real_html(data,total,**kwargs)
    monkeypatch.setattr(build,'build_voice_whole',voice)
    monkeypatch.setattr(build,'build_html',html)
    monkeypatch.setattr(build,'run',lambda *args:Path(args[-1]).write_bytes(b'png'))
    monkeypatch.setattr(delivery,'inspect',lambda *args:{'ok':True,'errors':[],'warnings':[]})
    monkeypatch.setattr(delivery,'render_assets',lambda *args:None)
    return cfg,calls


def test_resume_after_first_icon_download_keeps_the_same_job(tmp_path,monkeypatch):
    cfg,calls=_bg_setup(tmp_path,monkeypatch,clean=False)
    def hf(args,cwd=None):
        calls[args[0]]+=1
        if args[0]=='render':
            if calls['render']==1:raise ValueError('encode failed')
            Path(args[-1]).write_bytes(b'encoded video')
    monkeypatch.setattr(build,'_hyperframes',hf,raising=False)
    with pytest.raises(ValueError,match='encode'):build.produce(copy.deepcopy(cfg))
    result=build.produce(copy.deepcopy(cfg))
    assert result['ok'] and calls['voice']==1 and calls['check']==1


def test_resumed_clean_video_keeps_background_icons(tmp_path,monkeypatch):
    cfg,calls=_bg_setup(tmp_path,monkeypatch,clean=True,old_journal=True)
    def hf(args,cwd=None):
        calls[args[0]]+=1
        if args[0]=='render':
            if calls['render']==2:raise ValueError('clean render failed')
            Path(args[-1]).write_bytes(b'encoded video')
    monkeypatch.setattr(build,'_hyperframes',hf,raising=False)
    with pytest.raises(ValueError,match='clean'):build.produce(copy.deepcopy(cfg))
    build.produce(copy.deepcopy(cfg))
    assert calls['clean_art']==[True,True]


def test_successful_production_keeps_only_video_cover_and_post(tmp_path,monkeypatch):
    monkeypatch.setattr(build,'ROOT',tmp_path);monkeypatch.setattr(build,'TMP',tmp_path/'.build')
    monkeypatch.setattr(build,'ASSETS',tmp_path/'assets');build.ASSETS.mkdir()
    monkeypatch.setenv('KOMUR_OUT',str(tmp_path/'out'))
    cache=tmp_path/'.voice-cache';cache.mkdir();(cache/'take.json').write_text('{}')
    cfg=config();cfg['delivery']={'clean':True,'platform':'universal'}
    (tmp_path/'scenes.json').write_text(json.dumps(cfg))
    calls={'render':0}
    def voice(data,**kwargs):
        timed,total=__import__('composition_preview').timed_draft(data)
        data.update(timed);(build.ASSETS/'voice.m4a').write_bytes(b'voice');return total
    def hf(args,cwd=None):
        if args[0]=='render':calls['render']+=1;Path(args[-1]).write_bytes(b'encoded video')
    monkeypatch.setattr(build,'build_voice_whole',voice)
    monkeypatch.setattr(build,'_hyperframes',hf,raising=False)
    monkeypatch.setattr(build,'run',lambda *args:Path(args[-1]).write_bytes(b'png'))
    monkeypatch.setattr(delivery,'render_assets',lambda *args:None)
    monkeypatch.setattr(delivery,'inspect',lambda *args:{'ok':True,'errors':[],'warnings':[]})
    result=build.produce(copy.deepcopy(cfg))
    slug=cfg['slug'];out=tmp_path/'out'
    kept={p.name for folder in (out,output_layout.sources(out)) for p in folder.iterdir()}
    assert kept=={f'{slug}.mp4',f'{slug}-kapak.png',f'{slug}-aciklama.txt'}
    assert not (tmp_path/'.studio/work').exists() or not any((tmp_path/'.studio/work').iterdir())
    assert (cache/'take.json').is_file()
    listed=delivery.list_outputs(tmp_path,out)[0]
    assert listed['id']==result['id'] and not listed['stale'] and listed['video_url'] and listed['post_url']
    renders=calls['render']
    again=build.produce(copy.deepcopy(cfg))
    assert again['id']==result['id'] and calls['render']==renders


def test_command_line_production_prints_quality_warnings(tmp_path,monkeypatch,capsys):
    cfg,_=_bg_setup(tmp_path,monkeypatch,clean=False)
    def hf(args,cwd=None):
        if args[0]=='render':Path(args[-1]).write_bytes(b'encoded video')
    monkeypatch.setattr(build,'_hyperframes',hf,raising=False)
    monkeypatch.setattr(delivery,'inspect',lambda *args:{'ok':True,'errors':[],'warnings':['siyah kare uyarısı']})
    build.produce(copy.deepcopy(cfg))
    assert 'UYARI: siyah kare uyarısı' in capsys.readouterr().out
