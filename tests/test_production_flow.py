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
    assert output_layout.destination(tmp_path/'out',f'{cfg["slug"]}.srt').is_file()
    assert output_layout.destination(tmp_path/'out',f'{cfg["slug"]}-universal-paket.zip').is_file()
    assert all(output_layout.is_final(p.name) for p in (tmp_path/'out').iterdir())
