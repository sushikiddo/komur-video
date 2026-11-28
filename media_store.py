"""Bounded local media import; opaque names and ffprobe before publication."""
import json
import math
import os
from pathlib import Path
import subprocess
import uuid

MAX_BYTES=50*1024*1024
EXTENSIONS={'.png','.jpg','.jpeg','.webp','.mp4','.webm','.mov','.mp3','.wav','.m4a'}
IMAGE_CODECS={'.png':'png','.jpg':'mjpeg','.jpeg':'mjpeg','.webp':'webp'}
AUDIO_CODECS={'.mp3': {'mp3'}, '.wav': {'pcm_s16le','pcm_s24le','pcm_s32le','pcm_f32le','pcm_u8'}, '.m4a': {'aac','alac'}}


def _metadata(value):
    if value is None:
        value = {}
    if not isinstance(value, dict) or set(value) - {'source','credit','license'}:
        raise ValueError('Medya kaynak/kredi/lisans nesne olmalı.')
    out = {}
    for key in ('source','credit','license'):
        text = value.get(key, '')
        if not isinstance(text, str) or len(text) > 500 or any(ord(c)<32 and c not in '\n\t' for c in text):
            raise ValueError(f'{key}: en fazla 500 karakterlik metin yaz.')
        out[key] = text.strip() or 'unknown'
    return out


def _folder(root):
    root = Path(root).resolve()
    folder = root/'assets/support'
    if (root/'assets').is_symlink() or folder.is_symlink() or not folder.resolve().is_relative_to(root):
        raise ValueError('Medya klasörü proje içinde olmalı; bağlantı kullanılamaz.')
    return folder


def library(root):
    """Imported and legacy local assets; missing provenance is explicitly unknown."""
    folder = _folder(root)
    if not folder.is_dir():
        return []
    rows = []
    for file in sorted(folder.iterdir(), key=lambda p:p.name):
        if file.suffix.lower() not in EXTENSIONS or file.is_symlink() or not file.is_file():
            continue
        metadata = _metadata(None)
        name = file.name
        sidecar = file.with_suffix(file.suffix+'.json')
        if sidecar.is_file() and not sidecar.is_symlink() and sidecar.stat().st_size < 10_000:
            try:
                saved = json.loads(sidecar.read_text(encoding='utf-8'))
                metadata = _metadata({k:saved[k] for k in ('source','credit','license') if k in saved})
                name = str(saved.get('name', name))[:200]
            except (ValueError, TypeError, OSError):
                pass
        suffix = file.suffix.lower()
        rows.append({'path':'assets/support/'+file.name, 'name':name,
                     'kind':'audio' if suffix in AUDIO_CODECS else 'image' if suffix in IMAGE_CODECS else 'video',
                     'bytes':file.stat().st_size, **metadata})
    return rows


def _readable_media(info,suffix):
    if not isinstance(info,dict): return False
    if suffix in AUDIO_CODECS:
        streams=[s for s in info.get('streams',[]) if s.get('codec_type')=='audio']
        containers=set(info.get('format',{}).get('format_name','').split(','))
        try: duration=float(info.get('format',{}).get('duration',0))
        except (ValueError,TypeError): return False
        required={'.mp3':{'mp3'},'.wav':{'wav'},'.m4a':{'mov','mp4'}}[suffix]
        return bool(streams and math.isfinite(duration) and 0<duration<=3600
                    and containers & required and streams[0].get('codec_name') in AUDIO_CODECS[suffix])
    streams=[s for s in info.get('streams',[]) if s.get('codec_type')=='video']
    if not streams:
        return False
    codec=streams[0].get('codec_name')
    if suffix in IMAGE_CODECS:
        return codec==IMAGE_CODECS[suffix]
    containers=set(info.get('format',{}).get('format_name','').split(','))
    if suffix=='.webm':
        return bool(containers & {'webm','matroska'}) and codec in {'vp8','vp9','av1'}
    return bool(containers & {'mov','mp4'}) and codec=='h264'


def import_media(root,name,data,metadata=None):
    meta=_metadata(metadata)
    suffix=Path(str(name)).suffix.lower()
    if suffix not in EXTENSIONS or not isinstance(data,bytes) or not 0<len(data)<=MAX_BYTES:
        raise ValueError('PNG/JPG/WebP, MP4/WebM/MOV veya MP3/WAV/M4A seç; en fazla 50 MB.')
    folder=_folder(root)
    folder.mkdir(parents=True,exist_ok=True)
    ident=uuid.uuid4().hex
    pending=folder/f'.{ident}.part{suffix}'
    final=folder/f'{ident}{suffix}'
    sidecar=final.with_suffix(final.suffix+'.json')
    meta_pending=folder/f'.{ident}.json.tmp'
    try:
        pending.write_bytes(data)
        probe=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type,codec_name:format=format_name,duration','-of','json',str(pending)],capture_output=True,timeout=20)
        if probe.returncode or not _readable_media(json.loads(probe.stdout),suffix):
            raise ValueError('Dosya içeriği türüne uymuyor veya oynatılamıyor. Görsel/video ya da geçerli MP3/WAV/M4A (en fazla bir saat) seç.')
        meta_pending.write_text(json.dumps({'name':Path(str(name)).name[:200],**meta},ensure_ascii=False),encoding='utf-8')
        os.replace(meta_pending,sidecar)
        os.replace(pending,final)
    except BaseException:
        pending.unlink(missing_ok=True)
        meta_pending.unlink(missing_ok=True)
        sidecar.unlink(missing_ok=True)
        raise
    return f'assets/support/{final.name}'
