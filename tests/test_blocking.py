import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import blocking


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
