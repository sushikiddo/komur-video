import json
from types import SimpleNamespace

import pytest
import build
from app import procs
from app.pipeline import Pipeline
from test_app_pipeline import pipeline_env, _write_draft


def test_check_failure_keeps_actual_layout_reason_instead_of_truncated_tail(monkeypatch):
    report={'ok':False,'layout':{'findings':[
        {'severity':'error','code':'text_occluded','message':'Text is hidden beneath an opaque element.',
         'text':'KÖMÜR GAZETESİ','selector':'.mast b'},
        *[{'severity':'warning','message':'Long unrelated warning '*50} for _ in range(20)]
    ]}}
    calls=[]
    def run(command,**kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=1,stdout=json.dumps(report,ensure_ascii=False),stderr='progress '*300)
    monkeypatch.setattr(build.subprocess,'run',run)
    with pytest.raises(ValueError,match='KÖMÜR GAZETESİ') as error:build._hyperframes(['check'])
    assert 'text_occluded' in str(error.value) and '--json' in calls[0]
    assert 'progress' not in str(error.value)


def test_pipeline_shows_render_failure_reason_on_main_status(pipeline_env,monkeypatch):
    _write_draft(pipeline_env)
    def fail(log):
        log('ValueError: HyperFrames kontrolü başarısız: KÖMÜR GAZETESİ katmanın altında kalıyor.')
        return 1
    monkeypatch.setattr(procs,'run_render',fail)
    pipe=Pipeline(pipeline_env,sync=True)
    assert pipe.start_render()
    assert pipe.status()['state']=='error'
    assert 'KÖMÜR GAZETESİ' in pipe.status()['message']
