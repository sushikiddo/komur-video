import io
from pathlib import Path
import subprocess
import sys
import wave

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import music
import sfx


def scene(action='try', prop='lamp'):
    return {'id':'a','start':0,'dur':2,'speech':1.8,'text':'Kömür düğmeye bastı ışık yandı',
            'wt':[('Kömür',0,.2),('düğmeye',.3,.5),('bastı',.6,.8),('ışık',1,1.2),('yandı',1.4,1.8)],
            'stage':{'set':'desk','prop':prop,'action':action,'emotion':'curious','shot':'medium',
                     'at_word':3,'reveal_word':5}, 'sound':{'quiet':True,'accent':'contact'}}


def test_sound_design_is_opt_in_and_story_accents_use_same_contact_word(tmp_path):
    cfg={'sfx':True,'scenes':[scene()]}
    legacy=sfx.soundtrack(cfg,tmp_path)
    assert legacy['quiet']==[] and legacy['ambience'] is None
    cfg['sound_design']={'enabled':True}
    scored=sfx.soundtrack(cfg,tmp_path)
    assert scored['quiet']==[(.6,1.4,-9.0)]
    # Built-in source must exist; no fake ambience or generated replacement.
    assert scored['events']==[]
    folder=tmp_path/'assets/sfx';folder.mkdir(parents=True)
    (folder/'click-soft.mp3').write_bytes(b'present')
    scored=sfx.soundtrack(cfg,tmp_path)
    assert scored['events']==[(folder/'click-soft.mp3',.6,-20.0)]
    assert sfx.soundtrack(cfg,tmp_path)==scored


def test_ambience_requires_real_contained_audio_and_bounded_gain(tmp_path):
    cfg={'sound_design':{'enabled':True,'ambience':{'src':'assets/support/missing.wav','volume_db':-32}},'scenes':[]}
    assert sfx.validate(cfg,tmp_path)
    folder=tmp_path/'assets/support';folder.mkdir(parents=True)
    (folder/'room.wav').write_bytes(b'present')
    cfg['sound_design']['ambience']['src']='assets/support/room.wav'
    assert sfx.validate(cfg,tmp_path)==[]
    assert sfx.soundtrack(cfg,tmp_path)['ambience']==folder/'room.wav'
    cfg['sound_design']['ambience']['volume_db']=float('nan')
    assert sfx.validate(cfg,tmp_path)
    cfg['sound_design']['ambience']={'src':'../private.wav'}
    assert sfx.validate(cfg,tmp_path)


def test_actual_ffmpeg_mix_accepts_ambience_and_quiet_word_windows(tmp_path):
    voice=tmp_path/'voice.wav';ambient=tmp_path/'ambient.wav'
    for target,amplitude in [(voice,2000),(ambient,200)]:
        with wave.open(str(target),'wb') as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000)
            import math, struct
            f.writeframes(b''.join(struct.pack('<h',int(amplitude*math.sin(n*.12))) for n in range(16000)))
    graph=music.mix_graph(2,None,0,-20,[],ambience=True,ambience_db=-32,quiet=[(.6,1.4,-9)])
    output=tmp_path/'mixed.m4a'
    result=subprocess.run(music.mix_command(voice,None,[],graph,output,ambience=ambient),capture_output=True,timeout=30)
    assert result.returncode==0,result.stderr.decode(errors='replace')
    probe=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(output)],capture_output=True,text=True,timeout=10)
    assert abs(float(probe.stdout)-2)<.1
    assert 'between(t,0.6,1.4)' in graph


def test_legacy_mix_graph_unchanged_when_new_design_is_absent():
    assert music.mix_graph(2,None,0,-20,[]) is None
    assert music.score({'scenes':[scene()]})==[]


@pytest.mark.parametrize('cfg',[None, [], {'scenes':None}, {'scenes':[None,4,{}]}])
def test_sound_validation_never_crashes_on_malformed_scene_container(cfg):
    assert isinstance(sfx.validate(cfg),list)
