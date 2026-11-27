import json
from pathlib import Path
import pytest
import draft_store


def test_save_records_previous_and_restores_exact_content(tmp_path):
    path=tmp_path/'scenes.json'
    old={'title':'İlk fikir','slug':'14-ilk','scenes':[{'text':'Bir soru.'}]}
    new={**old,'title':'Yeni fikir'}
    draft_store.save(path,old)
    first=draft_store.revision(path)
    draft_store.save(path,new)
    versions=draft_store.versions(path)
    assert len(versions)==2 and first in {v['id'] for v in versions}
    assert draft_store.load(path,first)==old
    assert json.loads(path.read_text(encoding='utf-8'))==new
    draft_store.save(path,new)
    assert len(draft_store.versions(path))==2


def test_failed_atomic_write_keeps_current_draft(tmp_path,monkeypatch):
    path=tmp_path/'scenes.json'
    draft_store.save(path,{'title':'Korunan'})
    original=path.read_bytes()
    replace=draft_store.os.replace
    def fail_current(source,target):
        if Path(target)==path:raise OSError('disk error')
        return replace(source,target)
    monkeypatch.setattr(draft_store.os,'replace',fail_current)
    with pytest.raises(OSError):draft_store.save(path,{'title':'Kaybolmamalı'})
    assert path.read_bytes()==original
    assert not list(tmp_path.glob('*.tmp'))


def test_unknown_or_escaping_revision_never_reads_other_file(tmp_path):
    path=tmp_path/'scenes.json'
    for ident in ('../private','a'*63,True,'a'*64):
        with pytest.raises(ValueError):draft_store.load(path,ident)


def test_corrupt_current_can_be_recovered_from_history(tmp_path):
    path=tmp_path/'scenes.json'
    draft_store.save(path,{'title':'Sağlam'})
    ident=draft_store.revision(path)
    path.write_text('{broken',encoding='utf-8')
    assert draft_store.revision(path) is None
    assert draft_store.load(path,ident)=={'title':'Sağlam'}
