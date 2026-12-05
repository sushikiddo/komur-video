import copy
import json
from pathlib import Path
import pytest
import composition_preview


def config():
    return {'title':'Bir soru','slug':'14-bir-soru','world':'gece','engine':'elevenlabs','voice':'Alp','model':'eleven_v4',
            'scenes':[{'id':'ilk','text':'Bir sınır var mı?','say':'Bir sınır var mı?','head':['BİR','SORU'],'visual':'none','blocking':'sor'},
                      {'id':'son','text':'Bu yalnız bir örnek.','say':'Bu yalnız bir örnek.','head':['BİR','ÖRNEK'],'visual':'none'}]}


def test_estimated_word_times_are_monotonic_and_draft_unchanged():
    cfg=config();original=copy.deepcopy(cfg)
    timed,total=composition_preview.timed_draft(cfg)
    assert cfg==original and total>0
    assert timed['scenes'][1]['start']>timed['scenes'][0]['start']
    assert len(timed['scenes'][0]['wt'])==4
    assert all(s['start']<=w[1]<w[2]<=s['start']+s['dur'] for s in timed['scenes'] for w in s['wt'])


def test_preview_never_calls_voice_or_changes_root_files(tmp_path,monkeypatch):
    root_index=tmp_path/'index.html';root_index.write_text('keep',encoding='utf-8')
    root_voice=tmp_path/'assets/voice.m4a';root_voice.parent.mkdir();root_voice.write_bytes(b'keep audio')
    monkeypatch.setattr(composition_preview.build,'build_voice',lambda *a,**k:pytest.fail('no TTS'))
    result=composition_preview.create(config(),tmp_path)
    assert result['ok'] and result['timing']=='estimated'
    page=composition_preview.page_file(tmp_path,result['url'])
    text=page.read_text(encoding='utf-8')
    assert '<audio ' not in text and 'komur-preview' in text and 'event.source' in text
    assert root_index.read_text()=='keep' and root_voice.read_bytes()==b'keep audio'


def test_preview_rejects_unsafe_scene_id_before_build(tmp_path):
    cfg=config();cfg['scenes'][0]['id']='bad" onclick="x'
    with pytest.raises(ValueError):composition_preview.create(cfg,tmp_path)


def test_unresolved_visual_proposal_has_silent_rehearsal_without_svg_or_generation(tmp_path,monkeypatch):
    cfg=config();original=copy.deepcopy(cfg)
    cfg['scenes'][0]['visual_plan']={'mode':'realistic','prompt':'Kraterden yükselen kül bulutu.',
        'at_word':1,'reveal_word':2,'focus':{'x':40,'y':50,'scale':1.2},
        'animation':{'background':'#142030','layers':[{'name':'Krater',
            'paths':[{'d':'M100 300 L400 100 L700 300 Z','fill':'#64748b'}]}]}}
    original=copy.deepcopy(cfg)
    monkeypatch.setattr(composition_preview.visuals,'generate',lambda *a,**k:pytest.fail('rehearsal must not generate images'))
    monkeypatch.setattr(composition_preview.build,'build_voice',lambda *a,**k:pytest.fail('rehearsal must not generate voice'))
    result=composition_preview.create(cfg,tmp_path)
    source=composition_preview.page_file(tmp_path,result['url']).read_text(encoding='utf-8')
    assert 'story-art' not in source and 'support-frame' not in source
    assert result['warnings'] and cfg==original
    assert not (tmp_path/'.studio/visual-cache').exists()


@pytest.mark.parametrize('field', ['_bgart','_support_src','_envelope'])
def test_preview_strips_untrusted_and_legacy_private_metadata(tmp_path,field):
    cfg=config();cfg['scenes'][0][field]={'main':'x)"><script>parent.alert(1)</script>','sats':[],'opacity':1}
    result=composition_preview.create(cfg,tmp_path)
    source=composition_preview.page_file(tmp_path,result['url']).read_text(encoding='utf-8')
    assert 'parent.alert' not in source and field in cfg['scenes'][0]


def test_preview_rejects_escape_or_unapproved_asset(tmp_path):
    (tmp_path/'assets').mkdir()
    for relative in ('../../.env','assets/../secret.txt','assets/.env','assets/voice.m4a'):
        assert composition_preview.asset_file(tmp_path,relative) is None


def test_preview_resolves_catalog_media_on_copy_and_reports_missing_media(tmp_path,monkeypatch):
    cfg=config();cfg['scenes'][0]['support']={'kind':'catalog','query':'rocket','alt':'Roket'}
    def resolve(data,root):
        data['scenes'][0]['_support_src']='assets/support/rocket.png'
    monkeypatch.setattr(composition_preview.supporting,'resolve',resolve)
    result=composition_preview.create(cfg,tmp_path)
    source=composition_preview.page_file(tmp_path,result['url']).read_text(encoding='utf-8')
    assert 'assets/support/rocket.png' in source and '_support_src' not in cfg['scenes'][0]
    def missing(*args,**kwargs):raise ValueError('katalog görseli alınamadı')
    monkeypatch.setattr(composition_preview.supporting,'resolve',missing)
    cfg['title']='Uncached'
    with pytest.raises(ValueError,match='katalog'):composition_preview.create(cfg,tmp_path)


def test_mixed_staged_story_does_not_flash_a_blank_frame_between_actions(tmp_path):
    cfg=config();cfg['world']='uzay'
    cfg['scenes'][0]['stage']={'set':'space','prop':'rocket','action':'enter','emotion':'curious','shot':'wide'}
    result=composition_preview.create(cfg,tmp_path)
    source=composition_preview.page_file(tmp_path,result['url']).read_text(encoding='utf-8')
    assert 'id="fx"' not in source
    assert 'stage-theme-space' in source and '#sc-son' in source
