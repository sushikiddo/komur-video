"""Persistent, content-addressed whole-script takes. Never store API keys here."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import uuid


def request_key(request):
    return hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def list_takes(folder, request):
    root = Path(folder) / request_key(request)
    result = []
    if root.is_dir():
        for path in root.glob('*/take.json'):
            if not re.fullmatch(r'[a-f0-9]{32}', path.parent.name):
                continue
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
                if (path.parent / 'raw.mp3').is_file() and (path.parent / 'words.json').is_file():
                    result.append({'id':path.parent.name, 'label':data.get('label', 'Okuma'), 'created':data.get('created', 0)})
            except (OSError, ValueError):
                continue
    return sorted(result, key=lambda t:(t['created'],t['id']))


def obtain(folder, request, generate, selected=None, fresh=False):
    import time
    root = Path(folder) / request_key(request)
    if selected is not None and (not isinstance(selected, str) or not re.fullmatch(r'[a-f0-9]{32}', selected)):
        raise ValueError('Geçersiz okuma kimliği.')
    takes = list_takes(folder, request)
    if selected and not any(t['id'] == selected for t in takes):
        raise ValueError('Metin veya ses ayarları değişti; bu okuma artık eşleşmiyor. Yeniden ses üret.')
    take = selected or (takes[-1]['id'] if takes and not fresh else None)
    if take:
        path = root / take
        return take, path / 'raw.mp3', json.loads((path / 'words.json').read_text(encoding='utf-8'))
    take = uuid.uuid4().hex
    pending = root / ('.' + take)
    pending.mkdir(parents=True)
    try:
        words = generate(pending / 'raw.mp3')
        if not (pending / 'raw.mp3').is_file() or not (pending / 'raw.mp3').stat().st_size or not words:
            raise ValueError('Ses veya kelime zamanları boş.')
        (pending / 'words.json').write_text(json.dumps(words, ensure_ascii=False), encoding='utf-8')
        (pending / 'take.json').write_text(json.dumps({'label':f'Okuma {len(takes)+1}', 'created':time.time()}), encoding='utf-8')
        pending.rename(root / take)
    except BaseException:
        shutil.rmtree(pending, ignore_errors=True)
        raise
    return take, root / take / 'raw.mp3', words
