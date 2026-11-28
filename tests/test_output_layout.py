import json
from pathlib import Path

import pytest
import delivery
import output_layout
import production
import project_archive


def test_published_files_are_separated_and_still_downloadable(tmp_path):
    out=tmp_path/'videos';folder=tmp_path/'working';folder.mkdir()
    files={}
    for role,name in [('video','video.mp4'),('clean','clean.mp4'),('cover','cover.png')]:
        files[role]=folder/name;files[role].write_bytes(role.encode())
    cfg={'slug':'99-folder','title':'Örnek','delivery':{'platform':'shorts'},'scenes':[
        {'id':'one','text':'Bir örnek.','start':0,'speech':1,'dur':2,'wt':[('Bir',0,.4),('örnek.',.5,1)]}]}
    record=delivery.publish(tmp_path,out,cfg,cfg,files['video'],files['clean'],files['cover'],{'errors':[]},folder)
    assert {p.name for p in out.iterdir()}=={'99-folder.mp4','99-folder-temiz.mp4','99-folder-kapak.png'}
    source=output_layout.sources(out)
    assert {p.suffix for p in source.iterdir()}=={'.txt','.srt','.vtt','.json','.zip'}
    assert record['ok'] and not record['stale']
    for role in ('video','clean','cover','post','srt','vtt','report','package'):
        name=record[role+'_url'].rsplit('/',1)[-1]
        assert delivery.resolve(tmp_path,out,record['id'],name).is_file()
    # Supporting artifacts remain resumable even outside both project and video roots.
    project=tmp_path/'project';project.mkdir()
    with production.Run(project,cfg,out=out,cached=True) as job:
        job.complete('package',[source/'99-folder.srt'])
        assert job.valid('package')
    target=tmp_path/'restored-project';target.mkdir()
    backup=project_archive.create(tmp_path,out)
    incoming=project_archive.stage(target,backup['path'].read_bytes())
    restored_out=tmp_path/'restored-videos'
    result=project_archive.restore(target,restored_out,incoming['id'])
    assert result['ok']
    recovered=delivery.list_outputs(target,restored_out)
    assert len(recovered)==1 and recovered[0]['ok']
    for p in restored_out.rglob('*'):
        if p.is_file():assert output_layout.is_final(p.name)
    assert list(output_layout.sources(restored_out).rglob('*.srt'))


def test_other_sibling_folders_and_misplaced_videos_are_not_trusted(tmp_path):
    out=tmp_path/'videos'
    outside=tmp_path/'unrelated'/'data.txt';outside.parent.mkdir();outside.write_text('private')
    assert not output_layout.contains(out,outside)
    misplaced=output_layout.sources(out)/'99-video.mp4'
    assert not output_layout.contains(out,misplaced)
    for name in ('../outside.txt','nested/file.txt','C:secret.txt'):
        with pytest.raises(ValueError):output_layout.destination(out,name)


def test_linked_source_root_is_rejected_before_writing(tmp_path,monkeypatch):
    out=tmp_path/'videos';source=output_layout.sources(out)
    monkeypatch.setattr(Path,'is_junction',lambda p:p==source,raising=False)
    with pytest.raises(ValueError,match='bağlantı'):output_layout.destination(out,'99-notes.txt')
    assert not source.exists()
