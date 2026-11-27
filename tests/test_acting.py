from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build


def test_acting_is_deterministic_and_uses_actual_energy():
    cfg = {'slug':'test', '_envelope':[(0,0),(.2,.8),(.4,0)],
           'scenes':[{'id':'a','start':0,'dur':1,'speech':.8,'visual':'none','tone':'merakli',
                      'emphasis':[2],'wt':[('Bir',.1,.3),('sınır',.5,.8)]}]}
    first = build.komur_js(cfg, 1, [])
    assert first == build.komur_js(cfg, 1, [])
    assert '0.26' not in first
    assert 'scaleY: 0.03' in first
    assert 'scaleY: 0.806' in first
    assert '0.500' in first
