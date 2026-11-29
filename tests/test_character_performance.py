"""Narrative acting must remain planted, bounded and distinct from lip sync."""
import copy
import re
import xml.etree.ElementTree as ET

import pytest

import blocking
import build
import direction
import worlds


def scene(mode='goster', tone='merakli', dur=5):
    return dict(id='take', start=10, speech=4, dur=dur, visual='none',
                blocking=mode, tone=tone,
                support=dict(kind='animation', presentation='scene', at_word=2, reveal_word=4),
                wt=[('İlk',10,10.4),('ayrıntı',11,11.4),('sonucu',12,12.4),('değiştirdi',13,13.8)])


def tween_values(js, selector, prop):
    return [float(value) for line in js.splitlines() if f'"{selector}"' in line
            for value in re.findall(rf'\b{prop}: (-?[\d.]+)',line)]


def test_rig_articulates_above_the_hips_without_moving_the_planted_feet():
    root=ET.fromstring(build.KOMUR_SVG)
    ns={'svg':'http://www.w3.org/2000/svg'}
    direct={child.get('id') for child in root}
    assert {'leg-left','leg-right','komur-upper'} <= direct
    upper=root.find("svg:g[@id='komur-upper']",ns)
    assert {'arm-left','arm-right','komur-head'} <= {child.get('id') for child in upper}
    assert upper.find(".//svg:g[@id='pupils']",ns) is not None
    assert upper.find(".//svg:g[@id='leg-left']",ns) is None


def test_costumes_stay_attached_to_the_body_part_that_moves():
    ns={'svg':'http://www.w3.org/2000/svg'}
    for world in worlds.WORLDS.values():
        if not world.accessory:
            continue
        root=ET.fromstring(build.komur_svg(world))
        anchor='komur-upper' if world.id=='poster' else 'komur-head'
        assert root.find(f".//svg:g[@id='{anchor}']/svg:g[@id='acc']",ns) is not None


def test_wide_media_gets_a_small_planted_adjustment_instead_of_a_cross_frame_slide():
    for index in (0,1):
        poses=blocking.keys(scene(),index)
        assert max(p['x'] for p in poses)-min(p['x'] for p in poses) <= 60
        assert len({p['y'] for p in poses})==len({p['scale'] for p in poses})==1


def test_new_sentences_keep_the_presenter_mark_and_facing_until_a_deliberate_move():
    previous=None
    for index,mode in enumerate(('sor','goster','tepki','anlat','goster')):
        poses=blocking.keys(scene(mode),index)
        state=lambda pose:(pose['x'],pose['y'],pose['scale'],pose['flip'])
        if previous is not None:
            assert state(poses[0])==previous
        assert all(state(pose)==state(poses[0]) for pose in poses)
        previous=state(poses[-1])
    authored=scene();authored['komur']='sol'
    assert blocking.keys(authored,5)[0]['x'] < 540
    assert blocking.keys(authored,5)[0]['flip']==1
    authored['komur']='sag'
    assert blocking.keys(authored,0)[0]['x'] > 540
    assert blocking.keys(authored,0)[0]['flip']==-1


def test_serious_reaction_holds_its_ground_and_reduces_body_exaggeration():
    serious=scene('tepki','ciddi');normal=scene('tepki')
    poses=blocking.keys(serious,0)
    assert len({p['scale'] for p in poses})==1
    assert max(p['x'] for p in poses)-min(p['x'] for p in poses) <= 20
    quiet_js=blocking.gesture_animation(serious)
    normal_js=blocking.gesture_animation(normal)
    assert max(map(abs,tween_values(quiet_js,'#komur-head','rotation'))) < max(map(abs,tween_values(normal_js,'#komur-head','rotation')))


@pytest.mark.parametrize('mode',blocking.MODES)
@pytest.mark.parametrize('duration',[.001,.04,.12,5])
def test_each_take_is_finite_immutable_and_finishes_inside_its_scene(mode,duration):
    value=scene(mode,dur=duration);before=copy.deepcopy(value)
    js=blocking.animation(value,0,first=True)
    assert value==before and js==blocking.animation(value,0,first=True)
    assert not any(token in js for token in ('repeat:','onComplete','onUpdate','Math.random','setTimeout'))
    for line in js.splitlines():
        at=float(re.search(r', ([\d.]+)\);$',line).group(1))
        duration_match=re.search(r'duration: ([\d.]+)',line)
        assert 10 <= at <= 10+duration+.00011
        assert not duration_match or at+float(duration_match.group(1)) <= 10+duration+.00011


def test_word_anchored_look_leads_the_paw_then_returns_to_the_viewer():
    js=blocking.gesture_animation(scene())
    looks=[line for line in js.splitlines() if '"#pupils"' in line]
    assert '10.2000);' in looks[0] and 'y: -7' in looks[0]
    assert 'x: 0, y: 0' in looks[-1]
    assert any('"#arm-right"' in line and 'rotation: -72' in line and '11.0000);' in line for line in js.splitlines())


def test_stage_and_legacy_cuts_restore_the_new_posture_groups():
    reset=direction.reset_animation({'start':7.5})
    rest=blocking.rest_animation({'start':7.5,'dur':2})
    for selector in ('#komur-upper','#komur-head'):
        assert f'"{selector}"' in reset and f'"{selector}"' in rest
    # Body acting must never override the audio envelope's mouth opening.
    assert '#mouth' not in blocking.posture_animation(scene())


def test_blocking_has_one_gaze_owner_without_legacy_emphasis_shakes():
    value=scene();value['emphasis']=[1,2]
    js=build.komur_js({'slug':'proof','scenes':[value]},15,[])
    assert 'yoyo' not in '\n'.join(line for line in js.splitlines() if '"#komur"' in line or '"#ears"' in line)
    pupil_lines=[line for line in js.splitlines() if '"#pupils"' in line]
    assert len(pupil_lines)==2


@pytest.mark.parametrize('mode',blocking.MODES)
@pytest.mark.parametrize('cue,reveal',[(1,1),(1,4),(2,2),(2,4)])
def test_scene_cut_and_coincident_word_cues_never_compete_for_the_same_joint(mode,cue,reveal):
    value=scene(mode)
    value['support'].update(at_word=cue,reveal_word=reveal)
    # The same invariants apply to later cuts, not only the opening pose.
    js=blocking.animation(value,1,first=False)
    lanes={}
    for line in js.splitlines():
        duration=re.search(r'duration: ([\d.]+)',line)
        if not duration or float(duration.group(1))==0:
            continue
        at=float(re.search(r', ([\d.]+)\);$',line).group(1))
        selector=re.search(r'tl\.to\("([^"]+)"',line).group(1)
        for prop in re.findall(r'\b(x|y|rotation|scaleX|scaleY):',line):
            lane=lanes.setdefault((selector,prop),[])
            stop=at+float(duration.group(1))
            assert all(stop<=old_start+.00011 or at>=old_stop-.00011 for old_start,old_stop in lane),(selector,prop,line)
            lane.append((at,stop))
