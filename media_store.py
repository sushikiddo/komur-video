"""Bounded local media import; opaque names and ffprobe before publication."""
import json
import os
from pathlib import Path
import subprocess
import uuid

MAX_BYTES=50*1024*1024
EXTENSIONS={'.png','.jpg','.jpeg','.webp','.mp4','.webm','.mov'}
IMAGE_CODECS={'.png':'png','.jpg':'mjpeg','.jpeg':'mjpeg','.webp':'webp'}


def _readable_media(info,suffix):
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


def import_media(root,name,data):
    suffix=Path(str(name)).suffix.lower()
    if suffix not in EXTENSIONS or not isinstance(data,bytes) or not 0<len(data)<=MAX_BYTES:
        raise ValueError('PNG/JPG/WebP görsel veya MP4/WebM/MOV video seç; en fazla 50 MB.')
    folder=Path(root)/'assets/support'
    folder.mkdir(parents=True,exist_ok=True)
    ident=uuid.uuid4().hex
    pending=folder/f'.{ident}.part{suffix}'
    final=folder/f'{ident}{suffix}'
    try:
        pending.write_bytes(data)
        probe=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type,codec_name:format=format_name','-of','json',str(pending)],capture_output=True,timeout=20)
        if probe.returncode or not _readable_media(json.loads(probe.stdout),suffix):
            raise ValueError('Dosya içeriği türüne uymuyor veya tarayıcıda oynatılamıyor. PNG/JPG/WebP, H.264 MP4/MOV veya VP8/VP9/AV1 WebM seç.')
        os.replace(pending,final)
    except BaseException:
        pending.unlink(missing_ok=True)
        raise
    return f'assets/support/{final.name}'
