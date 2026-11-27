import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import supporting


def scene(**extra):
    return {'id':'x','start':1,'dur':5,'speech':4,'text':'Bir sınır var ama duvar yok.',
            'wt':[(w,1+i*.5,1+i*.5+.3) for i,w in enumerate('Bir sınır var ama duvar yok.'.split())],
            'support':{'kind':'diagram','model':'boundary','alt':'Görüş alanı ve ötesi','title':'GÖRÜŞ SINIRI','labels':['Görebildiğimiz','Ötesi'],'at_word':2,'reveal_word':5},**extra}


def test_diagram_is_explanatory_and_timed_from_speech():
    s=scene()
    assert supporting.validate({'scenes':[s]}) == []
    html=supporting.markup(s)
    assert 'Görebildiğimiz' in html and 'Ötesi' in html and 'role="img"' in html
    assert 'Görüş alanı ve ötesi' in html
    js=supporting.animation(s)
    assert '1.500' in js and '3.000' in js
    assert js==supporting.animation(copy.deepcopy(s))


def test_media_paths_escape_and_missing_files_rejected_before_generation(tmp_path):
    s=scene()
    for src in ['https://example.com/a.mp4','../private.mp4','assets/../../private.mp4','C:/secret.mp4']:
        s['support']={'kind':'video','src':src,'alt':'test','credit':'source'}
        assert supporting.validate({'scenes':[s]},root=tmp_path)
    assets=tmp_path/'assets'; assets.mkdir()
    (assets/'clip.mp4').write_bytes(b'video')
    s['support']={'kind':'video','src':'assets/clip.mp4','alt':'A < B','credit':'Kaynak <örnek>'}
    assert supporting.validate({'scenes':[s]},root=tmp_path)==[]
    text=supporting.markup(s)
    assert 'muted' in text and 'data-start=' in text and 'A &lt; B' in text
    assert 'Kaynak &lt;örnek&gt;' in text


def test_wrong_model_anchors_and_bad_arrays_are_errors():
    for data in [{'kind':'diagram','model':'unknown','alt':'x'},
                 {'kind':'diagram','model':'flow','alt':'x','labels':None},
                 {'kind':'diagram','model':'cycle','alt':'x','at_word':True},
                 {'kind':'diagram','model':'comparison','alt':'x','reveal_word':99}]:
        s=scene();s['support']=data
        assert supporting.validate({'scenes':[s]})


def test_old_scenes_have_no_support_output():
    assert supporting.validate({'scenes':[{'text':'Merhaba'}]})==[]
    assert supporting.markup({'id':'a'})==''
