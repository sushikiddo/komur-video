import json
import pytest
from app.pipeline import Pipeline
from test_app_pipeline import pipeline_env
from test_studio_pipeline import prepare


def test_studio_reports_real_cache_and_disconnected_youtube_without_network(pipeline_env):
    prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    studio=pipe.status()['studio']
    assert studio['youtube']['connected'] is False
    assert studio['cost']['quota']['remaining'] is None
    assert studio['profile']['listened'] is False
    assert studio['preflight']['checks']


def test_profile_endpoint_does_not_accept_nonexistent_current_take(pipeline_env):
    prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    assert pipe.studio_action('profile',{'voice_notes':'Sakin, meraklı ve kısa cümleler.'})['ok']
    assert pipe.status()['studio']['profile']['voice_notes'].startswith('Sakin')
    bad=pipe.studio_action('profile',{'favourite':{'request_key':'0'*64,'id':'a'*32},'listened':True})
    assert not bad['ok']


def test_mutations_respect_job_lock_but_cancel_does_not_deadlock(pipeline_env):
    prepare(pipeline_env);pipe=Pipeline(pipeline_env,sync=True)
    pipe.lock.acquire()
    try:
        assert pipe.studio_action('profile',{'voice_notes':'x'})['message']=='meşgul'
        assert not pipe.studio_action('cancel',{})['ok']
    finally:pipe.lock.release()


def test_hook_library_ui_assets_define_mechanisms_and_grid():
    from pathlib import Path
    import storytelling

    root = Path(__file__).resolve().parent.parent
    studio_js = (root / 'app' / 'static' / 'studio.js').read_text(encoding='utf-8')
    index_html = (root / 'app' / 'static' / 'index.html').read_text(encoding='utf-8')
    studio_css = (root / 'app' / 'static' / 'studio.css').read_text(encoding='utf-8')

    assert 'HOOK_MECHANISMS' in studio_js
    for key, label in storytelling.MECHANISMS.items():
        assert f"'{key}'" in studio_js and f"'{label}'" in studio_js
    assert 'hook-grid' in index_html and 'hook-grid' in studio_css
    assert 'hook-gate' in index_html and 'hook-gate' in studio_css
    assert 'hook-card' in studio_js and 'hook-card' in studio_css
