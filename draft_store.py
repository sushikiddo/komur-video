"""Atomic drafts and content-addressed recovery copies, private to app/draft."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import time
import uuid

LIMIT=30


def encoded(data):
    if not isinstance(data,dict):raise ValueError('Taslak bir JSON nesnesi olmalı.')
    return json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2).encode('utf-8')


def revision_of(data):
    return hashlib.sha256(encoded(data)).hexdigest()


def revision(path):
    try:return revision_of(json.loads(Path(path).read_text(encoding='utf-8')))
    except (OSError,ValueError):return None


def _atomic(path,content):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    pending=path.with_name(f'.{path.name}.{uuid.uuid4().hex}.tmp')
    try:
        with pending.open('wb') as stream:
            stream.write(content);stream.flush();os.fsync(stream.fileno())
        os.replace(pending,path)
    finally:pending.unlink(missing_ok=True)


def remember(path,reason='Kaydedildi',data=None):
    path=Path(path)
    if data is None:
        try:data=json.loads(path.read_text(encoding='utf-8'))
        except (OSError,ValueError):return None
    content=encoded(data);ident=revision_of(data)
    folder=path.parent/'versions'
    target=folder/f'{ident}.json'
    if not target.is_file():
        _atomic(target,content)
        metadata={'id':ident,'title':data.get('title','Taslak'),'slug':data.get('slug',''),
                  'created':time.time(),'reason':str(reason)[:100]}
        _atomic(folder/f'{ident}.meta.json',json.dumps(metadata,ensure_ascii=False).encode('utf-8'))
    return ident


def save(path,data,reason='Kaydedildi'):
    path=Path(path)
    content=encoded(data)
    remember(path,'Önceki taslak')
    ident=remember(path,reason,data)
    _atomic(path,content)
    for item in versions(path,limit=None)[LIMIT:]:
        for suffix in ('.json','.meta.json'):
            (path.parent/'versions'/f'{item["id"]}{suffix}').unlink(missing_ok=True)
    return ident


def versions(path,limit=LIMIT):
    folder=Path(path).parent/'versions';result=[]
    for metadata in folder.glob('*.meta.json'):
        try:
            data=json.loads(metadata.read_text(encoding='utf-8'))
            ident=data.get('id')
            if (isinstance(ident,str) and re.fullmatch(r'[a-f0-9]{64}',ident)
                    and (folder/f'{ident}.json').is_file() and isinstance(data.get('created'),(int,float))):
                result.append(data)
        except (OSError,ValueError,AttributeError):continue
    return sorted(result,key=lambda item:(item['created'],item['id']),reverse=True)[:limit]


def load(path,ident):
    if not isinstance(ident,str) or not re.fullmatch(r'[a-f0-9]{64}',ident):
        raise ValueError('Geçersiz taslak sürümü.')
    try:
        data=json.loads((Path(path).parent/'versions'/f'{ident}.json').read_text(encoding='utf-8'))
        if hashlib.sha256(encoded(data)).hexdigest()!=ident:raise ValueError('Taslak sürümü bozulmuş.')
        return data
    except (OSError,ValueError) as exc:
        raise ValueError('Taslak sürümü bulunamadı veya okunamıyor.') from exc
