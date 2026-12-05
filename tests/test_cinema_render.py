"""Sinema işaretlemesi, hareket ve eski çıktı sözleşmesi."""
import copy
import json
import re
import sys
from pathlib import Path

import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build
import layouts
import supporting
import worlds


LEGACY_SCENE = {'id': 'old', 'start': 1, 'dur': 7, 'speech': 7, 'text': 'Bir eski sahne.', 'head': ['ESKI', 'SAHNE'], 'visual': 'none', 'support': {'kind': 'image', 'src': 'assets/example.png', 'alt': 'Örnek', 'presentation': 'scene', 'focus': {'x': 25, 'y': 50, 'scale': 1.2}}}
LEGACY_HTML = '\n    <section id="sc-old" class="clip scene with-support" data-start="1" data-duration="7">\n      <div class="support support-scene" role="img" aria-label="Örnek"><div class="support-frame"><img class="support-media" src="assets/example.png" alt="Örnek"></div></div><h1 class="head" data-layout-allow-overlap><span class="l1">ESKI</span><span class="l2">SAHNE</span></h1>\n      \n    </section>'
LEGACY_JS = 'tl.fromTo("#sc-old .support", {opacity: 0}, {opacity: 1, duration: 0.22, immediateRender: false}, 1.050);\ntl.fromTo("#sc-old .support .support-frame", {scale: 1, transformOrigin: "25% 50%"}, {scale: 1.2, duration: 0.650, ease: "power2.inOut", immediateRender: false}, 3.000);'


def cinema(**extra):
    s=copy.deepcopy(LEGACY_SCENE)
    s.update(layout='sinema', **extra)
    return s


def test_legacy_outputs_are_byte_identical():
    assert build.scene_html(LEGACY_SCENE, worlds.get('gece')) == LEGACY_HTML
    assert supporting.animation(LEGACY_SCENE) == LEGACY_JS
    bare={k:v for k,v in LEGACY_SCENE.items() if k!='support'}
    assert supporting.animation(bare) == ''


def test_cinema_reuses_scene_presentation_without_card():
    s=cinema()
    s['support'].pop('presentation')
    markup=build.scene_html(s,worlds.get('gece'))
    assert 'lay-sinema' in markup
    assert 'support support-scene support-cinema' in markup
    assert 'class="card' not in markup
    assert layouts.komur_pos(s) == 'kose'


def test_cinema_css_scopes_fullscreen_and_readability():
    css=supporting.CSS
    assert re.search(r'\.support\.support-cinema\s*\{[^}]*inset:\s*0[;}]',css)
    assert 'object-fit:cover' in css.replace(' ','')
    assert re.search(r'\.support-cinema::after[^}]*linear-gradient',css)
    assert re.search(r'lay-sinema \.head[^}]*z-index',css)
    assert 'cinema-sub' in css


def movements(s):
    js=supporting.animation(s)
    pattern=r'tl.fromTo\("#sc-old \.support \.support-frame", (\{"[^}]+\}), (\{"[^}]+\}), ([0-9.]+)\);'
    return js, [(json.loads(a),json.loads(b),float(t)) for a,b,t in re.findall(pattern,js)]


def test_every_shot_moves_and_hard_cuts_at_scene_relative_time():
    s=cinema()
    s['support']['shots']=[{'at':at,'x':x,'y':50,'scale':scale} for at,x,scale in [(0,25,1.15),(2.3,50,1.25),(4.7,75,1.35)]]
    js,moves=movements(s)
    assert len(moves)==3
    directions=[]
    for i,(a,b,t) in enumerate(moves):
        shot=s['support']['shots'][i]
        assert t==pytest.approx(s['start']+shot['at'],abs=.0001)
        assert a['transformOrigin']==f"{shot['x']}% {shot['y']}%"
        assert b['ease']=='none' and b['immediateRender'] is False
        assert b['duration']>2
        assert 1<=a['scale']<=1.35 and 1<=b['scale']<=1.35
        directions.append(b['xPercent']-a['xPercent'])
        assert f'tl.set("#sc-old .support .support-frame", ' in js
        assert f', {t:.4f});' in js
    assert directions[0]*directions[1]<0 and directions[1]*directions[2]<0
    assert 'power2.inOut' not in js  # tek focus hareketiyle çakışmaz
    assert sum(b['duration'] for _,b,_ in moves)==pytest.approx(s['dur'])


@pytest.mark.parametrize('shots',[[],[{'at':0,'x':0,'y':100,'scale':1}]])
def test_empty_and_single_shots_are_safe(shots):
    s=cinema(dur=1.2,speech=1.2)
    s['support']['shots']=shots
    js,moves=movements(s)
    assert len(moves)==len(shots)
    assert 'NaN' not in js


def test_explicit_shots_work_in_existing_scene_presentation():
    s=copy.deepcopy(LEGACY_SCENE)
    s['support']['shots']=[{'at':0,'x':50,'y':50,'scale':1.2}]
    assert len(movements(s)[1])==1


def test_cinema_reactions_follow_shot_cuts():
    import blocking
    js = blocking.cinema_reactions(cinema())
    assert js.count('tl.to("#komur"') == len(build.layouts.shots_of(cinema())) - 1
    assert '"#pupils"' in js


def test_cinema_reactions_skip_other_layouts():
    import blocking
    assert blocking.cinema_reactions(copy.deepcopy(LEGACY_SCENE)) == ''


def test_cinema_without_real_image_falls_back_to_normal_layout():
    s = cinema()
    s['support'] = {'kind': 'animation', 'alt': 'x', 'presentation': 'scene', 'art': {'background': '#000', 'layers': []}}
    assert build.layouts.layout_of(s) != 'sinema'
    import check_scenes
    errors, warnings = check_scenes.validate_variety([s])
    assert not any('sinema' in e for e in errors)
    assert any('sinema düzeninin gerçek görseli yok' in w for w in warnings)
