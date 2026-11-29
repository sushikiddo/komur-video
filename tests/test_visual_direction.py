"""Narration-aligned reveals preserve sources and hold their completed actions."""
import copy
import json
import subprocess

import pytest

import scene_art
import supporting
import visuals
from test_automatic_visuals import PNG, art, planned, importer


def timed(support):
    return {'id':'detail','text':'Film çantanın içinde kaldı.','start':2,'dur':5,'speech':4,
            'wt':[('Film',2,2.6),('çantanın',2.8,3.3),('içinde',4,4.5),('kaldı.',5.2,5.8)],
            'support':support}


def events(script):
    """Execute generated JS, rather than guessing timeline times from its source."""
    program='const events=[]; const tl={fromTo:(...args)=>events.push(["fromTo",...args]),to:(...args)=>events.push(["to",...args]),set:(...args)=>events.push(["set",...args])};\n'
    output=subprocess.check_output(['node','-e',program+script+'\nprocess.stdout.write(JSON.stringify(events));'],text=True)
    return json.loads(output)


def test_detail_move_occurs_on_the_reveal_word_and_then_holds():
    support={'kind':'image','presentation':'scene','src':'assets/frame.png','alt':'Film çantada',
             'focus':{'x':30,'y':65,'scale':1.25},'at_word':1,'reveal_word':3}
    scene=timed(support)
    moves=[e for e in events(supporting.animation(scene)) if e[0]=='fromTo' and '.support-frame' in e[1]]
    assert len(moves)==1
    _,selector,before,after,at=moves[0]
    assert before['scale']==1 and after['scale']==1.25 and at==4
    assert at+after['duration']<scene['start']+scene['dur']-.5
    assert before['transformOrigin']=='30% 65%'
    assert 'support-frame' in supporting.markup(scene)
    assert '.support-media' not in selector  # timed video/media itself is never transformed
    assert supporting.animation(scene)==supporting.animation(copy.deepcopy(scene))


def test_no_automatic_push_when_the_story_has_no_detail_to_show():
    scene=timed({'kind':'image','presentation':'scene','src':'assets/frame.png','alt':'Genel plan'})
    assert not any('scale' in event[2] or (len(event)>3 and isinstance(event[3],dict) and 'scale' in event[3])
                   for event in events(supporting.animation(scene)))


def test_narrated_action_starts_on_its_word_and_settles_before_the_scene_ends():
    drawing=art();drawing['layers'][1].update(at_word=3,appear=.1)
    scene=timed({'kind':'animation','presentation':'scene','art':drawing,'alt':'Kül yükseliyor','at_word':1})
    result=events(supporting.animation(scene))
    movement=next(e for e in result if e[0]=='fromTo' and 'art-layer-1' in e[1])
    assert movement[-1]==4  # exact narration timestamp wins over proportional appear
    assert movement[3]['y']==-90 and movement[-1]+movement[3]['duration']<6.5
    hidden=next(e for e in result if e[0]=='set' and 'art-layer-1' in e[1])
    shown=next(e for e in result if e[0]=='to' and 'art-layer-1' in e[1])
    assert hidden[2]['opacity']==0 and hidden[-1]==2
    assert shown[2]['opacity']==1 and shown[-1]==4


@pytest.mark.parametrize('focus',[
    None,{'x':True,'y':50,'scale':1.2},{'x':float('nan'),'y':50,'scale':1.2},
    {'x':50,'y':float('inf'),'scale':1.2},{'x':101,'y':50,'scale':1.2},
    {'x':50,'y':50,'scale':2},{'x':10**1000,'y':50,'scale':1.2},
    {'x':50,'y':50,'scale':1.2,'css':'url(secret)'},
])
def test_untrusted_focus_is_rejected(focus):
    assert scene_art.validate_focus(focus)
    cfg=planned();cfg['scenes'][0]['visual_plan']['focus']=focus
    assert supporting.validate(cfg)


@pytest.mark.parametrize('anchor',[0,-1,True,1.5,99])
def test_layer_word_anchors_are_checked_in_both_plan_and_resolved_support(anchor):
    drawing=art();drawing['layers'][1]['at_word']=anchor
    cfg=planned();cfg['scenes'][0]['visual_plan']['animation']=drawing
    assert supporting.validate(cfg)
    scene=timed({'kind':'animation','presentation':'scene','art':drawing,'alt':'Kül yükseliyor'})
    assert supporting.validate({'scenes':[scene]})


def test_framing_changes_reuse_the_same_generated_pixels_and_preserve_speech(tmp_path,monkeypatch,importer):
    calls=[]
    monkeypatch.setattr(visuals,'generate',lambda *args:calls.append(1) or PNG)
    cfg=planned();first=cfg['scenes'][0]
    first['visual_plan']['focus']={'x':40,'y':70,'scale':1.15}
    before=copy.deepcopy(cfg)
    visuals.prepare(tmp_path,cfg)
    source=first['support']['src']
    first['visual_plan']['focus']['scale']=1.3
    visuals.prepare(tmp_path,cfg)
    assert len(calls)==1 and first['support']['src']==source
    assert first['support']['focus']['scale']==1.3
    assert [s['say'] for s in cfg['scenes']]==[s['say'] for s in before['scenes']]
    assert first['support']['credit']==visuals.CREDIT


def test_manual_media_and_its_directed_focus_remain_unchanged(tmp_path,monkeypatch):
    cfg=planned();scene=cfg['scenes'][0]
    scene['support']={'kind':'video','presentation':'scene','src':'assets/user.mp4',
                      'alt':'Kendi kaydı','credit':'Kullanıcı',
                      'focus':{'x':25,'y':55,'scale':1.2},'reveal_word':3}
    cfg['scenes']=cfg['scenes'][:1];before=copy.deepcopy(scene['support'])
    monkeypatch.setattr(visuals,'generate',lambda *args:pytest.fail('Manual media must not generate pixels'))
    visuals.prepare(tmp_path,cfg)
    assert scene['support']==before
    assert '#support-layer-detail .support' in supporting.animation(timed(before))


def test_invalid_layer_cannot_trigger_an_external_generation(tmp_path,monkeypatch):
    cfg=planned();cfg['scenes'][0]['visual_plan']['animation']['layers'][1]['at_word']=100
    monkeypatch.setattr(visuals,'generate',lambda *args:pytest.fail('Invalid scene crossed generation boundary'))
    with pytest.raises(ValueError,match='at_word'):visuals.prepare(tmp_path,cfg)


def test_plan_only_reveals_keep_exact_word_cues_through_generation_and_cache(tmp_path,monkeypatch,importer):
    calls=[];monkeypatch.setattr(visuals,'generate',lambda *args:calls.append(1) or PNG)
    cfg=planned();first=cfg['scenes'][0]
    first['visual_plan'].update(at_word=2,reveal_word=3,focus={'x':40,'y':55,'scale':1.2})
    visuals.prepare(tmp_path,cfg)
    assert first['support']['at_word']==2 and first['support']['reveal_word']==3
    # The edited plan owns the next shot's timing; stale resolved cues cannot win.
    first['visual_plan']['reveal_word']=4
    visuals.prepare(tmp_path,cfg)
    assert len(calls)==1 and first['support']['reveal_word']==4
    first['visual_plan']={'at_word':3,**{k:v for k,v in first['visual_plan'].items() if k not in ('at_word','reveal_word')}}
    visuals.prepare(tmp_path,cfg)
    assert first['support']['at_word']==3 and 'reveal_word' not in first['support']


@pytest.mark.parametrize('cues',[{'at_word':True},{'reveal_word':99},
                               {'at_word':3,'reveal_word':2},{'at_word':0}])
def test_bad_plan_word_cues_fail_before_image_service(tmp_path,monkeypatch,cues):
    cfg=planned();cfg['scenes'][0]['visual_plan'].update(cues)
    monkeypatch.setattr(visuals,'generate',lambda *args:pytest.fail('Invalid timing crossed service boundary'))
    assert supporting.validate(cfg)
    with pytest.raises(ValueError):visuals.prepare(tmp_path,cfg)
