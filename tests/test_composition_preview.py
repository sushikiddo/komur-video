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


def _realistic_plan(prompt, archive_query=None):
    plan={
        'mode':'realistic',
        'prompt':prompt,
        'at_word':1,
        'reveal_word':2,
        'focus':{'x':40,'y':50,'scale':1.2},
        'animation':{'background':'#142030','layers':[{'name':'Katman',
            'paths':[{'d':'M100 300 L400 100 L700 300 Z','fill':'#64748b'}]}]},
    }
    if archive_query is not None:
        plan['archive']=archive_query
    return plan


def test_preview_uses_free_archive_and_never_calls_gemini_or_chatgpt(tmp_path,monkeypatch):
    cfg=config()
    cfg['scenes'][0]['visual_plan']=_realistic_plan(
        'Historical photograph of the Harvard Mark II moth logbook',
        archive_query='Harvard Mark II moth logbook',
    )
    original=copy.deepcopy(cfg)
    seen_queries=[]

    def fake_archive(root,query):
        seen_queries.append(query)
        return {
            'src':'assets/support/arch-moth.jpg',
            'source':'https://commons.wikimedia.org/wiki/File:H96566k.jpg',
            'credit':'US Navy',
            'license':'Public domain',
        }

    monkeypatch.setattr(composition_preview.visuals.archive,'fetch_image',fake_archive)
    monkeypatch.setattr(composition_preview.visuals,'generate',lambda *a,**k:pytest.fail('preview must not call Gemini generate'))
    monkeypatch.setattr(composition_preview.visuals,'generate_chatgpt',lambda *a,**k:pytest.fail('preview must not call ChatGPT generate'))
    monkeypatch.setattr(composition_preview.build,'build_voice',lambda *a,**k:pytest.fail('preview must not call TTS'))

    result=composition_preview.create(cfg,tmp_path)
    source=composition_preview.page_file(tmp_path,result['url']).read_text(encoding='utf-8')
    assert seen_queries==['Harvard Mark II moth logbook']
    assert 'assets/support/arch-moth.jpg' in source
    assert result['warnings']==[]
    assert cfg==original


def test_preview_warns_only_for_missing_archive_scenes_with_count(tmp_path,monkeypatch):
    cfg=config()
    cfg['scenes'][0]['visual_plan']=_realistic_plan('First shot',archive_query='Harvard Mark II moth')
    cfg['scenes'][1]['visual_plan']=_realistic_plan('Second shot',archive_query='Krakatoa eruption 1883')
    original=copy.deepcopy(cfg)

    def fake_archive(root,query):
        if 'Harvard' in query:
            return {
                'src':'assets/support/arch-first.jpg',
                'source':'https://commons.wikimedia.org/wiki/File:First.jpg',
                'credit':'Archive',
                'license':'Public domain',
            }
        return None

    monkeypatch.setattr(composition_preview.visuals.archive,'fetch_image',fake_archive)
    monkeypatch.setattr(composition_preview.visuals,'generate',lambda *a,**k:pytest.fail('no Gemini'))
    monkeypatch.setattr(composition_preview.visuals,'generate_chatgpt',lambda *a,**k:pytest.fail('no ChatGPT'))

    result=composition_preview.create(cfg,tmp_path)
    source=composition_preview.page_file(tmp_path,result['url']).read_text(encoding='utf-8')
    assert 'assets/support/arch-first.jpg' in source
    assert len(result['warnings'])==1
    assert '1 sahne' in result['warnings'][0]
    assert cfg==original


def test_preview_survives_archive_network_error_with_warning(tmp_path,monkeypatch):
    cfg=config()
    cfg['scenes'][0]['visual_plan']=_realistic_plan('First shot',archive_query='Harvard Mark II moth')
    original=copy.deepcopy(cfg)

    def broken_archive(root,query):
        raise OSError('network unreachable')

    monkeypatch.setattr(composition_preview.visuals.archive,'fetch_image',broken_archive)
    monkeypatch.setattr(composition_preview.visuals,'generate',lambda *a,**k:pytest.fail('no Gemini'))
    monkeypatch.setattr(composition_preview.visuals,'generate_chatgpt',lambda *a,**k:pytest.fail('no ChatGPT'))

    result=composition_preview.create(cfg,tmp_path)
    source=composition_preview.page_file(tmp_path,result['url']).read_text(encoding='utf-8')
    assert result['ok'] is True
    assert 'support-frame' not in source
    assert result['warnings'] and '1 sahne' in result['warnings'][0]
    assert cfg==original


def test_preview_key_changes_when_archive_result_changes(tmp_path,monkeypatch):
    cfg=config()
    cfg['scenes'][0]['visual_plan']=_realistic_plan('First shot',archive_query='Harvard Mark II moth')
    monkeypatch.setattr(composition_preview.visuals,'generate',lambda *a,**k:pytest.fail('no Gemini'))
    monkeypatch.setattr(composition_preview.visuals,'generate_chatgpt',lambda *a,**k:pytest.fail('no ChatGPT'))

    monkeypatch.setattr(composition_preview.visuals.archive,'fetch_image',lambda root,query:None)
    first=composition_preview.create(cfg,tmp_path)
    first_html=composition_preview.page_file(tmp_path,first['url']).read_text(encoding='utf-8')
    assert 'assets/support/arch-new.jpg' not in first_html

    monkeypatch.setattr(composition_preview.visuals.archive,'fetch_image',lambda root,query:{
        'src':'assets/support/arch-new.jpg',
        'source':'https://commons.wikimedia.org/wiki/File:New.jpg',
        'credit':'Archive',
        'license':'Public domain',
    })
    second=composition_preview.create(cfg,tmp_path)
    second_html=composition_preview.page_file(tmp_path,second['url']).read_text(encoding='utf-8')
    assert second['url']!=first['url']
    assert 'assets/support/arch-new.jpg' in second_html
    assert second['warnings']==[]


def test_preview_reuses_existing_visual_cache_without_generation(tmp_path,monkeypatch):
    import production
    cfg=config()
    prompt='Cached dramatic scene shot'
    cfg['scenes'][0]['visual_plan']=_realistic_plan(prompt,archive_query='Nonexistent archive query')
    img_path=tmp_path/'assets/support/cached-shot.png'
    img_path.parent.mkdir(parents=True)
    img_path.write_bytes(b'\x89PNG\r\n\x1a\ncached')
    key=composition_preview.visuals.key_for(prompt)
    cache_dir=tmp_path/'.studio/visual-cache'
    cache_dir.mkdir(parents=True)
    (cache_dir/f'{key}.json').write_text(json.dumps({
        'src':'assets/support/cached-shot.png',
        'sha256':production.digest(img_path),
        'credit':composition_preview.visuals.CREDIT,
    }),encoding='utf-8')

    monkeypatch.setattr(composition_preview.visuals.archive,'fetch_image',lambda root,query:None)
    monkeypatch.setattr(composition_preview.visuals,'generate',lambda *a,**k:pytest.fail('no Gemini'))
    monkeypatch.setattr(composition_preview.visuals,'generate_chatgpt',lambda *a,**k:pytest.fail('no ChatGPT'))

    result=composition_preview.create(cfg,tmp_path)
    source=composition_preview.page_file(tmp_path,result['url']).read_text(encoding='utf-8')
    assert 'assets/support/cached-shot.png' in source
    assert result['warnings']==[]
