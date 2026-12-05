"""Local channel guidance and memory of successfully rendered episodes.

Listening is a person's explicit record, never a result of rendering or probing.
Take references are historical evidence; they never select a future TTS take.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import re
import uuid

import brand
import storytelling

LIMITS = {'name': 80, 'identity': 4000, 'personality': 2000,
          'voice_notes': 2000, 'favourite_notes': 2000}
DEFAULT = {'version': 1, 'name': 'Kömür', 'identity': brand.IDENTITY,
           'personality': 'Sıcak, meraklı, sakin; mizah olaydan doğar.',
           'voice_notes': '', 'listened': False, 'favourite': None, 'favourite_notes': ''}


def _path(root, name):
    base = Path(root).resolve()
    folder = base / '.studio'
    target = folder / name
    if folder.is_symlink() or target.is_symlink() or not target.resolve().is_relative_to(base):
        raise ValueError('Kanal kaydı proje içinde olmalı; bağlantı kullanılamaz.')
    return target


def _read(root, name, default):
    target = _path(root, name)
    if not target.exists():
        return copy.deepcopy(default)
    if target.stat().st_size > 2_000_000:
        raise ValueError('Kanal kaydı çok büyük.')
    try:
        return json.loads(target.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError('Kanal kaydı okunamadı; mevcut dosya korunuyor.') from exc


def _write(root, name, data):
    target = _path(root, name)
    target.parent.mkdir(parents=True, exist_ok=True)
    pending = target.with_name('.' + uuid.uuid4().hex + '.tmp')
    try:
        with pending.open('x', encoding='utf-8') as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(pending, target)
    finally:
        pending.unlink(missing_ok=True)


def _validated(data):
    if not isinstance(data, dict) or set(data) - set(DEFAULT):
        raise ValueError('Bilinmeyen kanal profil alanı.')
    if data.get('version', 1) != 1 or type(data.get('version', 1)) is not int:
        raise ValueError('Profil sürümü 1 olmalı.')
    for key, maximum in LIMITS.items():
        value = data.get(key, DEFAULT[key])
        if not isinstance(value, str) or len(value) > maximum or (key in ('name', 'identity') and not value.strip()):
            raise ValueError(f'{key}: en fazla {maximum} karakterlik metin olmalı.')
    if type(data.get('listened', False)) is not bool:
        raise ValueError('listened yalnız true/false olabilir.')
    ref = data.get('favourite')
    if ref is not None:
        if (not isinstance(ref, dict) or set(ref) != {'request_key', 'id'}
            or not isinstance(ref.get('request_key'), str) or not re.fullmatch(r'[0-9a-f]{64}', ref['request_key'])
            or not isinstance(ref.get('id'), str) or not re.fullmatch(r'[0-9a-f]{32}', ref['id'])):
            raise ValueError('Ses tercihi tam request_key ve take kimliğiyle kaydedilmeli.')
    return copy.deepcopy({**DEFAULT, **data})


def profile(root):
    return _validated(_read(root, 'channel.json', DEFAULT))


def save_profile(root, data):
    if not isinstance(data, dict):
        raise ValueError('Profil nesne olmalı.')
    old = profile(root)
    updated = _validated({**old, **data})
    if updated['favourite'] != old['favourite'] and 'listened' not in data:
        updated['listened'] = False
    _write(root, 'channel.json', updated)
    return updated


def episodes(root):
    data = _read(root, 'episodes.json', [])
    if not isinstance(data, list) or any(not isinstance(row, dict) for row in data):
        raise ValueError('Bölüm hafızası liste olmalı.')
    return data[-100:]


def remember_episode(root, cfg, manifest, *, output_root=None):
    """Record only a completed local render; idempotent by slug + content hash."""
    if not isinstance(cfg, dict) or not isinstance(manifest, dict) or manifest.get('ok') is not True:
        return None
    output = manifest.get('video', manifest.get('output'))
    if not isinstance(output, str) or not output:
        return None
    base = Path(root).resolve()
    allowed = Path(output_root).resolve() if output_root is not None else base
    video = (base / output).resolve()
    if not video.is_relative_to(allowed) or not video.is_file() or video.stat().st_size == 0 or video.suffix.lower() != '.mp4':
        return None
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    if manifest.get('sha256') and manifest['sha256'] != digest:
        raise ValueError('Bölüm çıktısının özeti manifest ile uyuşmuyor.')
    slug = str(cfg.get('slug', ''))[:120]
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,119}', slug):
        raise ValueError('Bölüm slug geçersiz.')
    scenes = [s for s in cfg.get('scenes', []) if isinstance(s, dict)][:40]
    props = list(dict.fromkeys(s['stage']['prop'] for s in scenes
        if isinstance(s.get('stage'), dict) and isinstance(s['stage'].get('prop'), str)))
    record = {'slug': slug, 'title': str(cfg.get('title', slug))[:200],
              'id': str(manifest.get('id', digest[:32]))[:64], 'sha256': digest,
              'created': str(manifest.get('created', ''))[:80], 'status': 'rendered',
              'props': props, 'events': [str(s.get('text', ''))[:500] for s in scenes if s.get('text')],
              'world': str(cfg.get('world', ''))[:80], 'video': video.relative_to(allowed).as_posix()}
    # Yalnız gerçekten kullanılan açılışın mekanizması; elle yazılan açılış etiketsiz kalır.
    opening = scenes[0].get('text') if scenes else None
    for hook in cfg.get('hooks') or []:
        if isinstance(hook, dict) and hook.get('text') == opening and hook.get('mechanism') in storytelling.MECHANISMS:
            record['mechanism'] = hook['mechanism']
            break
    history = [row for row in episodes(root) if not (row.get('slug') == slug and row.get('sha256') == digest)]
    _write(root, 'episodes.json', (history + [record])[-100:])
    return record


def context(root):
    p = profile(root)
    parts = ['Kalıcı kanal rehberi (düzenlenebilir kullanıcı notları)',
             p['name'] + ': ' + p['identity'], 'Karakter: ' + p['personality'],
             'Ses yönergesi: ' + p['voice_notes'], 'Tercih notu: ' + p['favourite_notes'],
             'Dinleme kaydı: ' + ('kullanıcı dinledi olarak işaretledi.' if p['listened'] else 'henüz kullanıcı onayı yok.')]
    history = episodes(root)[-8:]
    if history:
        parts.append('Başarılı render edilmiş bölüm hafızası (yayın/izlenme kanıtı değildir):')
        for row in history:
            parts.append(json.dumps({'title': row.get('title'), 'props': row.get('props', []),
                'events': row.get('events', [])}, ensure_ascii=False))
        parts.append('Geri çağırmayı yalnız buradaki gerçek nesne/olayla kur; yeni deney veya yayın iddiası uydurma.')
    return '\n'.join(parts)
