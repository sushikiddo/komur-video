"""Saved idea cards follow the existing transactional portable archive boundary."""
import copy
import json
import zipfile

import pytest

from app import ideas
import project_archive
from test_project_archive import packed, put
from test_studio_ideas import card


def store():
    saved=ideas._card(card())
    return {'version':1,'cards':[saved],'favorites':[copy.deepcopy(saved)]}


def test_idea_favorites_roundtrip_and_helper_prompts_remain_source_only(tmp_path):
    origin=tmp_path/'origin';target=tmp_path/'target';out=tmp_path/'out'
    data=store()
    put(origin,'.studio/ideas.json',json.dumps(data,ensure_ascii=False))
    for name in ('ideas.txt','assistant.txt'):
        put(origin,'app/prompts/'+name,'Portable helper instructions: '+name)
    result=project_archive.create(origin,out)
    with zipfile.ZipFile(result['path']) as archive:
        assert 'project/.studio/ideas.json' in archive.namelist()
        assert all('source/app/prompts/'+name in archive.namelist() for name in ('ideas.txt','assistant.txt'))
    put(target,'.studio/ideas.json',json.dumps({'version':1,'cards':[],'favorites':[]}))
    put(target,'app/prompts/ideas.txt','Keep installed prompt')
    incoming=project_archive.stage(target,result['path'].read_bytes())
    restored=project_archive.restore(target,out,incoming['id'])
    assert restored['ok']
    assert ideas._read(target)==data
    assert (target/'app/prompts/ideas.txt').read_text()=='Keep installed prompt'
    assert not (target/'app/prompts/assistant.txt').exists()
    assert not (target/'.voice-cache').exists()


@pytest.mark.parametrize('mutate',[
    lambda d:d.update(version=2),
    lambda d:d['favorites'][0].update(verification='verified'),
    lambda d:d['favorites'][0]['sources'][0].update(url='https://127.0.0.1/proof'),
    lambda d:d['cards'].append(copy.deepcopy(d['cards'][0])),
    lambda d:d.update(private='not-an-idea-field'),
])
def test_malformed_imported_ideas_rejected_before_staging_or_overwriting(tmp_path,mutate):
    current=store();old=put(tmp_path,'.studio/ideas.json',json.dumps(current)).read_bytes()
    incoming=store();mutate(incoming)
    raw=packed({'project/.studio/ideas.json':json.dumps(incoming).encode('utf-8')})
    with pytest.raises(ValueError):project_archive.stage(tmp_path,raw)
    assert (tmp_path/'.studio/ideas.json').read_bytes()==old
    assert not (tmp_path/'.studio/imports').exists()


def test_restore_revalidates_tampered_staged_idea_schema(tmp_path):
    initial=store()
    put(tmp_path,'.studio/ideas.json',json.dumps(initial))
    raw=packed({'project/.studio/ideas.json':json.dumps(store()).encode()})
    incoming=project_archive.stage(tmp_path,raw)
    malicious=store();malicious['favorites'][0]['id']='not-an-id'
    staged=tmp_path/'.studio/imports'/incoming['id']/'project.zip'
    staged.write_bytes(packed({'project/.studio/ideas.json':json.dumps(malicious).encode()}))
    restored=project_archive.restore(tmp_path,tmp_path/'out',incoming['id'])
    assert not restored['ok'] and ideas._read(tmp_path)==initial


def test_owner_validator_returns_copy_and_applies_same_store_bounds():
    data=store();before=copy.deepcopy(data)
    validated=ideas.validate_store(data)
    assert validated==data and data==before
    validated['favorites'][0]['title']='Changed copy'
    assert data==before
    eight_cards=[]
    for i in range(8):
        item=copy.deepcopy(data['cards'][0])
        item['id']=f'{i:032x}'
        eight_cards.append(item)
    assert len(ideas.validate_store({'version':1,'cards':eight_cards,'favorites':[]})['cards'])==8
    oversized={'version':1,'cards':eight_cards+[{**copy.deepcopy(data['cards'][0]),'id':f'{8:032x}'}],'favorites':[]}
    with pytest.raises(ValueError):ideas.validate_store(oversized)
