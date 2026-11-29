import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import supporting
import build
import worlds
from html.parser import HTMLParser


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
    assert 'Kaynak &lt;örnek&gt;' not in text  # attribution is exported in the post description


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


def test_catalog_is_colored_mask_and_resolved_asset_is_portable(tmp_path, monkeypatch):
    cached=tmp_path/'assets/bg/icon.png'
    cached.parent.mkdir(parents=True)
    cached.write_bytes(b'cached-icon')
    def icons(cfg,root):
        cfg['scenes'][0]['_bgart']={'main':'assets/bg/icon.png'}
    monkeypatch.setattr(supporting.bgart,'ensure_icons',icons)
    s=scene();s['support']={'kind':'catalog','query':'rocket','alt':'Roket'}
    supporting.resolve({'scenes':[s]},root=tmp_path)
    src=s['support']['src']
    assert (tmp_path/src).read_bytes()==b'cached-icon'
    assert s['support']['resolved_query']=='rocket'
    assert 'catalog-illustration' in supporting.markup(s)
    assert '<img ' not in supporting.markup(s)
    cached.unlink()
    monkeypatch.setattr(supporting.bgart,'ensure_icons',lambda *a,**k: (_ for _ in ()).throw(AssertionError('should reuse portable asset')))
    supporting.resolve({'scenes':[s]},root=tmp_path)


def test_video_has_no_timed_scene_ancestor_and_labels_end_with_scene():
    s=scene(head=['ÖRNEK','VİDEO'],visual='none')
    s['support']={'kind':'video','src':'assets/example.mp4','alt':'Örnek','credit':'Kaynak'}
    class Check(HTMLParser):
        def __init__(self):super().__init__();self.stack=[];self.found=False
        def handle_starttag(self,tag,attrs):
            attrs=dict(attrs)
            if tag=='video':
                self.found=True
                assert not any('data-start' in a for _,a in self.stack)
                assert 'data-start' in attrs
            if tag not in {'img','br','i','path','circle'}:self.stack.append((tag,attrs))
        def handle_endtag(self,tag):
            for i in range(len(self.stack)-1,-1,-1):
                if self.stack[i][0]==tag:self.stack=self.stack[:i];break
    parser=Check();parser.feed(build.scene_html(s,worlds.get('muze')))
    assert parser.found
    assert '#support-layer-x .support' in supporting.animation(s)
    assert '5.880' in supporting.animation(s)
