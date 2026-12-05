import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import blocking
import build


def test_mascot_changes_places_within_scene_and_leaves_visual_clear():
    scene={'start':0,'speech':5,'dur':6,'blocking':'goster','support':{'kind':'diagram','at_word':2,'reveal_word':4},
           'wt':[(str(i),i,i+.5) for i in range(5)]}
    keys=blocking.keys(scene,0)
    assert len(keys)>=2 and len({(k['x'],k['y']) for k in keys})>=2
    assert any(k['y'] < -400 for k in keys)
    assert all(0 < k['scale'] <=1.2 for k in keys)
    assert keys==blocking.keys(scene,0)


def test_invalid_blocking_does_not_reach_render():
    assert blocking.validate({'scenes':[{'blocking':'teleport'}]})
    assert blocking.validate({'scenes':[{'blocking':True}]})
    assert blocking.validate({'scenes':[{}]})==[]


def test_legacy_scene_resets_vertical_position_after_staged_scene():
    first={'id':'a','start':0,'speech':3,'dur':4,'blocking':'goster','visual':'none','wt':[]}
    second={'id':'b','start':4,'speech':3,'dur':4,'visual':'none','wt':[]}
    js=build.komur_js({'scenes':[first,second]},8,[])
    assert 'y: -1080' in js
    assert any('y: 0' in line and '4.00);' in line for line in js.splitlines())
    for ident,_ in blocking.JOINTS:
        assert any(f'"#{ident}"' in line and 'rotation: 0' in line and '4.0000);' in line for line in js.splitlines())


def test_short_scene_movement_finishes_before_scene_end():
    s={'start':10,'speech':.08,'dur':.12,'blocking':'tepki','wt':[]}
    assert all(10<=k['time']<10.12 for k in blocking.keys(s,0))


def test_full_body_and_paw_gestures_are_finite_and_word_timed():
    import xml.etree.ElementTree as ET
    svg=ET.fromstring(build.KOMUR_SVG.strip())
    ids={el.get('id') for el in svg.iter()}
    assert {'arm-left','arm-right','leg-left','leg-right'}<=ids
    s={'start':0,'speech':4,'dur':5,'blocking':'goster','support':{'at_word':2},'wt':[('Bir',0,.3),('örnek',1,1.5)]}
    js=blocking.gesture_animation(s)
    assert 'rotation: -72' in js and '1.0000);' in js
    assert 'repeat: -1' not in js
    assert js==blocking.gesture_animation(s)


def test_goster_with_own_card_keeps_mascot_below_the_card():
    s={'start':0,'speech':4,'dur':5,'blocking':'goster','visual':'chain','layout':'ust',
       'steps':['A','B','C'],'wt':[('Bir',0,.3),('örnek',1,1.5)]}
    assert all(k['y']>-400 for k in blocking.keys(s,0))
