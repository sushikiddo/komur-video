import copy
from pathlib import Path

import brand
import direction
import supporting
import blocking


def scene(kind='diagram'):
    return {'id':'demo','text':'Filmi çantaya koydu ve korudu.','start':0,'dur':4,'speech':3,
            'wt':[(w,i*.5,i*.5+.4)for i,w in enumerate('Filmi çantaya koydu ve korudu.'.split())],
            'support':{'kind':kind,'model':'flow','title':'Açıklayıcı model','alt':'Film çantaya yerleştiriliyor',
                       'labels':['FİLM','ÇANTA'],'at_word':1,'reveal_word':3}}


def test_generic_production_labels_never_appear_in_rendered_support():
    html=supporting.markup(scene())
    assert 'AÇIKLAYICI MODEL' not in html and 'Açıklayıcı model' not in html and 'GÖRSEL ÖRNEK' not in html
    assert 'FİLM' in html and 'ÇANTA' in html


def test_realistic_media_uses_wide_scene_without_burned_credits(tmp_path):
    s=scene('image');s['support'].update(src='assets/photo.jpg',credit='USGS / Example',source='https://www.usgs.gov/example',license='Public Domain',presentation='scene')
    assets=tmp_path/'assets';assets.mkdir();(assets/'photo.jpg').write_bytes(b'image')
    assert not supporting.validate({'scenes':[s]},root=tmp_path)
    html=supporting.markup(s)
    assert 'support-scene' in html and '<img' in html
    assert 'USGS / Example' not in html and 'Açıklayıcı model' not in html
    assert 'scale' not in supporting.animation(s)  # hold a meaningful shot until directed otherwise
    s['support']['focus']={'x':35,'y':60,'scale':1.2}
    assert 'scale' in supporting.animation(s) and '.support-frame' in supporting.animation(s)
    s['support']['presentation']='scene; background:url(secret)'
    assert supporting.validate({'scenes':[s]},root=tmp_path)


def test_attribution_moves_to_post_description_and_preserves_user_data():
    s=scene('image');s['support'].update(src='assets/photo.jpg',credit='USGS / Example',source='https://www.usgs.gov/example',license='Public Domain')
    cfg={'post':{'title':'Fotoğraf','description':'Bir hikâye.','tags':{}},'scenes':[s,copy.deepcopy(s)]}
    before=copy.deepcopy(cfg)
    post=supporting.attributed_post(cfg)
    assert cfg==before
    assert post['description'].count('https://www.usgs.gov/example')==1
    assert 'USGS / Example' in post['description'] and 'Public Domain' in post['description']


def test_generic_stage_captions_are_filtered_but_event_captions_survive():
    s=scene();s.pop('support');s['stage']={'set':'desk','prop':'file','action':'resolve','emotion':'pleased','shot':'medium','caption':'Açıklayıcı benzetme'}
    assert 'Açıklayıcı benzetme' not in direction.markup(s)
    assert 'stage-caption' not in direction.animation(s)
    s['stage']['caption']='Film kurtuldu'
    assert 'Film kurtuldu' in direction.markup(s)


def test_generator_guidance_requires_event_visuals_without_narrated_model_filler():
    text=brand.training_context()
    assert 'Açıklayıcı model' in text and 'konuşma' in text and 'gerçekçi' in text


def test_wide_media_keeps_the_mascot_below_the_picture_on_a_stable_mark():
    s=scene('image');s['support']['presentation']='scene';s['blocking']='goster'
    left=blocking.keys(s,0);right=blocking.keys(s,1)
    assert all(k['y']>=-120 for k in left+right)
    assert left==right
    assert left[0]['x']==left[1]['x']
    s['komur']='sol'
    assert blocking.keys(s,0)[0]['x']!=left[0]['x']
