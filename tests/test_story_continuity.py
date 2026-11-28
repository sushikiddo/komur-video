from copy import deepcopy
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import direction
import supporting


def scene(ident='a', **change):
    stage={'set':'workshop','prop':'lamp','action':'try','emotion':'curious','shot':'medium',
           'object_id':'test-lamp','at_word':2,'reveal_word':4}
    stage.update(change)
    return {'id':ident,'text':'Kömür düğmeye bastı ışık yandı','start':0,'dur':3,'speech':2.5,
            'wt':[('Kömür',0,.3),('düğmeye',.6,.9),('bastı',1,1.3),('ışık',1.8,2),('yandı',2.2,2.5)],'stage':stage}


def test_same_object_retains_changed_state_when_next_scene_is_seeked_directly():
    first=scene();second=scene('b',action='inspect',shot='close',camera_reason='Anahtarın açık kaldığını gör.')
    second['start']=3;second['wt']=[(w,t+3,e+3) for w,t,e in second['wt']]
    cfg={'scenes':[first,second]}
    direction.prepare(cfg)
    assert first['_stage_continuity']['initial'] is False
    assert second['_stage_continuity']['initial'] is True
    animation=direction.animation(second)
    assert 'opacity: 1' in animation.splitlines()[1] and '3.0000' in animation.splitlines()[1]
    assert direction.continuity_warnings(cfg)==[]
    snapshot=deepcopy(cfg)
    direction.prepare(cfg)
    assert cfg==snapshot


def test_reset_and_camera_motivation_are_explicit_and_legacy_has_no_state_metadata():
    old=scene();del old['stage']['object_id']
    cfg={'scenes':[old,scene('b'),scene('c',shot='close')]}
    direction.prepare(cfg)
    assert '_stage_continuity' not in old
    assert any('kadraj' in w for w in direction.continuity_warnings(cfg))
    cfg['scenes'][2]['stage']['reset']=True
    direction.prepare(cfg)
    assert cfg['scenes'][2]['_stage_continuity']['initial'] is False
    bad=scene(object_id='../bad',reset='yes',camera_reason=[])
    assert direction.validate({'scenes':[bad]})


def test_topic_specific_props_have_distinct_shapes_and_action_changes():
    outputs=[]
    for prop in ('battery','magnet','gear','scale','globe'):
        s=scene(prop=prop)
        assert direction.validate({'scenes':[s]})==[]
        markup=direction.markup(s)
        assert f'stage-prop-{prop}' in markup
        svg=markup[markup.index('<svg'):markup.index('</svg>')+6]
        ET.fromstring(svg)
        outputs.append(svg)
        assert direction.mascot_animation(s,0)
        assert 'stage-consequence' in direction.animation(s)
    assert len(set(outputs))==5


def test_concrete_explanatory_models_have_seekable_mechanism_motion():
    for model in ('circuit','orbit','balance','network'):
        s=scene()
        del s['stage']
        s['support']={'kind':'diagram','model':model,'alt':'Mekanizmayı gösteren model',
                      'labels':['Başlangıç','Sonuç'],'at_word':2,'reveal_word':4}
        assert supporting.validate({'scenes':[s]})==[]
        markup=supporting.markup(s)
        assert f'model-{model}' in markup
        assert 'mechanism' in markup and 'mechanism' in supporting.animation(s)
