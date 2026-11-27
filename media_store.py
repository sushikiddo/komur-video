"""Bounded local media import; opaque names and ffprobe before publication."""
import json
import os
from pathlib import Path
import subprocess
import uuid

MAX_BYTES=50*1024*1024
EXTENSIONS={'.png','.jpg','.jpeg','.webp','.mp4','.webm','.mov'}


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
        probe=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type','-of','json',str(pending)],capture_output=True,timeout=20)
        if probe.returncode or not any(s.get('codec_type')=='video' for s in json.loads(probe.stdout).get('streams',[])):
            raise ValueError('Görsel/video okunamadı; başka bir dosya seç.')
        os.replace(pending,final)
    except BaseException:
        pending.unlink(missing_ok=True)
        raise
    return f'assets/support/{final.name}'
