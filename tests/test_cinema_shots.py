"""Kadraj üretimi ve güvenli sahne girdileri."""
import sys
from pathlib import Path

import pytest
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import check_scenes
import layouts
import scene_art
import supporting


def scene(**extra):
    return {'id':'c','layout':'sinema','visual':'none','speech':7,'dur':7,
            'support':{'kind':'image','src':'assets/example.png','alt':'Örnek'},**extra}


def test_cinema_layout_is_known_and_has_no_card():
    s=scene()
    assert 'sinema' in layouts.LAYOUTS
    assert layouts.LAYOUT_DESC['sinema']
    assert layouts.layout_of(s)=='sinema'
    assert layouts.DEFAULT_KOMUR['sinema']=='kose'
    assert not layouts.has_card(s)


@pytest.mark.parametrize('duration,count',[(.8,1),(2.4,1),(7,3),(12,5),(40,5)])
def test_auto_shots_counts_and_bounds(duration,count):
    shots=layouts.auto_shots(scene(speech=duration,dur=duration))
    assert len(shots)==count
    assert shots[0]['at']==0
    for shot in shots:
        assert set(shot)=={'at','x','y','scale'}
        assert scene_art.validate_focus({k:v for k,v in shot.items() if k!='at'})==[]
        assert 0<=shot['at']<duration
    if duration==7:
        assert [s['x'] for s in shots]==[25,50,75]
        assert shots[0]['scale']==1.15 and shots[-1]['scale']==1.35
        assert all(2<=b['at']-a['at']<=3 for a,b in zip(shots,shots[1:]))
        assert 2<=duration-shots[-1]['at']<=3


def test_shots_are_opt_in_and_explicit_empty_is_preserved():
    assert layouts.shots_of({})==[]
    s=scene()
    assert layouts.shots_of(s)==layouts.auto_shots(s)
    s['support']['shots']=[]
    assert layouts.shots_of(s)==[]
    custom=[{'at':0,'x':20,'y':40,'scale':1.1}]
    s['support']['shots']=custom
    assert layouts.shots_of(s)==custom


@pytest.mark.parametrize('duration',[3.8,6.1,7,8.9,12])
def test_cut_intervals_and_final_shot_stay_between_two_and_three_seconds(duration):
    shots=layouts.auto_shots(scene(speech=duration,dur=duration))
    if len(shots)>1:
        times=[s['at'] for s in shots]+[duration]
        assert all(2-.0001<=b-a<=3+.0001 for a,b in zip(times,times[1:]))


@pytest.mark.parametrize('support',[None,{}, {'kind':'diagram','model':'flow'},
                                    {'kind':'catalog'}, {'kind':'animation'}])
def test_cinema_without_image_warns_and_falls_back(support):
    s=scene(support=support)
    errors,warnings=check_scenes.validate_variety([s])
    assert not any('sinema' in e for e in errors)
    assert any('sinema düzeninin gerçek görseli yok' in w for w in warnings)
    assert layouts.layout_of(s)!='sinema'


@pytest.mark.parametrize('shots',[
    None,{},[None],[{'at':0,'x':101,'y':50,'scale':1.2}],
    [{'at':0,'x':50,'y':-1,'scale':1.2}],
    [{'at':0,'x':50,'y':50,'scale':1.36}],
    [{'at':0,'x':50,'y':50,'scale':float('nan')}],
    [{'at':True,'x':50,'y':50,'scale':1.2}],
    [{'at':-1,'x':50,'y':50,'scale':1.2}],
    [{'at':7,'x':50,'y':50,'scale':1.2}],
    [{'at':float('inf'),'x':50,'y':50,'scale':1.2}],
    [{'at':1,'x':50,'y':50,'scale':1.2}],
    [{'at':0,'x':50,'y':50,'scale':1.2}]*2,
    [{'at':i,'x':50,'y':50,'scale':1.2} for i in range(6)],
])
def test_invalid_shots_are_errors(shots):
    s=scene()
    s['support']['shots']=shots
    errors,_=check_scenes.validate_variety([s])
    assert any('HATA:' in e and 'shots' in e for e in errors)


@pytest.mark.parametrize('shots',[[],[{'at':0,'x':0,'y':100,'scale':1}],
    [{'at':0,'x':25,'y':50,'scale':1.15},{'at':2.5,'x':75,'y':50,'scale':1.35}]])
def test_valid_shots_and_untimed_drafts(shots):
    s=scene()
    s['support']['shots']=shots
    assert check_scenes.validate_variety([s])[0]==[]
    s.pop('speech');s.pop('dur')
    assert check_scenes.validate_variety([s])[0]==[]


def test_build_support_validation_rejects_bad_shots_before_media_or_voice():
    s=scene()
    s['support']['shots']=[{'at':0,'x':101,'y':50,'scale':1.2}]
    assert any('shots' in e for e in supporting.validate({'scenes':[s]}))


def test_card_presentation_cannot_silently_drop_shots():
    s=scene(layout='kart')
    s['support']['shots']=[{'at':0,'x':50,'y':50,'scale':1.2}]
    errors,_=check_scenes.validate_variety([s])
    assert any('shots' in e for e in errors)
