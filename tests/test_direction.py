import copy
import json
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import direction


def scene(**stage):
    return {'id': 'demo', 'text': 'Kömür düğmeye dokundu ışık yandı', 'start': 10,
            'speech': 4, 'dur': 5,
            'wt': [('Kömür', 10, 10.5), ('düğmeye', 10.8, 11.3),
                   ('dokundu', 11.6, 12), ('ışık', 12.5, 13), ('yandı', 13.2, 14)],
            'stage': dict(set='workshop', prop='lamp', action='try', emotion='curious',
                          shot='medium', **stage)}


def changed(**kwargs):
    s = scene()
    s['stage'].update(kwargs)
    return s


def test_legacy_scenes_have_no_direction_output():
    s = {'id': 'old'}
    assert direction.validate({'scenes': [s]}) == []
    assert direction.markup(s) == direction.animation(s) == direction.mascot_animation(s, 0) == ''


def test_schema_is_strict_and_never_raises_for_malformed_metadata():
    for value in (None, False, [], '', 12):
        assert direction.validate({'scenes': [{'stage': value}]})
    for key in ('set', 'prop', 'action', 'emotion', 'shot'):
        for value in (None, [], {}, True, 'unknown'):
            assert direction.validate({'scenes': [changed(**{key: value})]})
        s = scene()
        del s['stage'][key]
        assert direction.validate({'scenes': [s]})
    assert direction.validate(None) == []
    assert direction.validate({'scenes': [None, 12, {}]}) == []
    assert direction.validate({'scenes': [scene()]}) == []


def test_word_anchors_are_one_based_ordered_and_checked_against_spoken_text():
    for value in (True, 0, -1, 6, 1.2, '2'):
        assert direction.validate({'scenes': [changed(at_word=value)]})
    assert direction.validate({'scenes': [changed(at_word=4, reveal_word=2)]})
    assert direction.validate({'scenes': [changed(at_word=2, reveal_word=4)]}) == []
    assert direction.validate({'scenes': [changed(caption='')]})
    assert direction.validate({'scenes': [changed(caption='a' * 141)]})


def test_original_sets_and_props_are_recognizable_valid_svg():
    outputs = []
    for prop in direction.PROPS:
        s = changed(prop=prop)
        markup = direction.markup(s)
        svg = markup[markup.index('<svg'):markup.rindex('</svg>') + 6]
        ET.fromstring(svg)
        assert f'stage-prop-{prop}' in markup
        assert 'stage-ground' in markup and 'stage-consequence' in markup
        assert 'data-start=' not in markup and '<video' not in markup
        outputs.append(markup)
    assert len(set(outputs)) == len(direction.PROPS)
    assert len({direction.markup(changed(set=world)) for world in direction.SETS}) == 5


def test_user_caption_and_scene_selectors_cannot_inject_markup_or_javascript():
    s = changed(caption='<img src=x onerror="alert(1)"> & ışık')
    s['id'] = 'x";alert(1);//'
    markup = direction.markup(s)
    assert '<img' not in markup and '&lt;img' in markup and '&amp;' in markup
    js = direction.animation(s)
    selectors = [json.loads(re.match(r'tl\.\w+\(("(?:[^"\\]|\\.)*")', line).group(1))
                 for line in js.splitlines()]
    assert all('\\22 ' in selector and '"' not in selector for selector in selectors)
    assert '</script>' not in direction.animation(dict(s, id='</script>'))
    assert 'immediateRender: false' in js


def test_motion_is_word_timed_deterministic_and_keeps_short_scenes_bounded():
    s = changed(at_word=2, reveal_word=4)
    before = copy.deepcopy(s)
    out = direction.animation(s) + direction.mascot_animation(s, 1)
    assert '10.8000);' in out and '12.5000);' in out
    assert out == direction.animation(s) + direction.mascot_animation(s, 1)
    assert s == before
    for forbidden in ('Math.random', 'Date.now', 'setInterval', 'setTimeout', 'repeat:', 'onComplete', 'onUpdate'):
        assert forbidden not in out
    for dur in (.001, .04, .12):
        tiny = scene()
        tiny.update(start=20, speech=dur, dur=dur, wt=[])
        for output in (direction.animation(tiny), direction.mascot_animation(tiny, 0, first=True)):
            for line in output.splitlines():
                at = float(re.search(r', ([\d.]+)\);$', line).group(1))
                duration = re.search(r'duration: ([\d.]+)', line)
                assert 20 <= at <= 20 + dur
                assert not duration or at + float(duration.group(1)) <= 20 + dur + .00011


def test_prop_actions_have_visible_consequence_and_distinct_performances():
    for prop in direction.PROPS:
        for action in direction.ACTIONS:
            s = changed(prop=prop, action=action)
            assert '.stage-consequence' in direction.animation(s)
            js = direction.mascot_animation(s, 0)
            assert '#pupils' in js and '#arm-right' in js and '#ears' in js
    assert len({direction.mascot_animation(changed(action=a), 0) for a in direction.ACTIONS}) == 6
    rocket = changed(prop='rocket', action='enter', reveal_word=4)
    assert '.stage-pilot' in direction.animation(rocket)
    assert 'opacity: 0' in direction.mascot_animation(rocket, 0)


def test_framing_and_expression_are_real_pose_changes_and_reset_at_scene_start():
    assert len({direction.mascot_animation(changed(shot=s), 0) for s in direction.SHOTS}) == 3
    assert len({direction.mascot_animation(changed(emotion=e), 0) for e in direction.EMOTIONS}) == 5
    js = direction.mascot_animation(scene(), 0)
    assert 'opacity: 1' in js and 'rotation: 0' in js
    assert '#mouth' in js and '#eyes' in js and '.lid' in js
    assert '.with-stage' in direction.CSS and '.story-film' in direction.CSS


def test_legacy_cut_restores_expression_and_rocket_visibility_without_owning_lip_sync():
    js = direction.reset_animation({'start': 7.5})
    for selector in ('#komur', '#pupils', '#eyes', '#ears', '#komur .lid', '#mouth',
                     '#arm-left', '#arm-right', '#leg-left', '#leg-right'):
        assert f'"{selector}"' in js
    assert 'opacity: 1, rotation: 0' in js
    mouth = next(line for line in js.splitlines() if '"#mouth"' in line)
    assert 'scaleX: 1' in mouth and 'scaleY' not in mouth
    assert all(line.endswith('7.5000);') for line in js.splitlines())
    for emotion in direction.EMOTIONS:
        expression = direction.mascot_animation(changed(emotion=emotion), 0)
        assert direction.reset_animation(scene()) in expression
