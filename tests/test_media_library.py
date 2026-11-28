import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import wave

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import media_store


def wave_bytes():
    out = io.BytesIO()
    with wave.open(out, 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(struct.pack('<h', 0) * 800)
    return out.getvalue()


def test_real_wav_import_records_source_and_unknown_licence(tmp_path):
    src = media_store.import_media(tmp_path, 'room.wav', wave_bytes(),
        metadata={'source': 'Yerel oda kaydı', 'credit': 'Ben'})
    assert (tmp_path/src).is_file()
    rows = media_store.library(tmp_path)
    assert len(rows) == 1 and rows[0]['path'] == src
    assert rows[0]['kind'] == 'audio' and rows[0]['name'] == 'room.wav'
    assert rows[0]['source'] == 'Yerel oda kaydı' and rows[0]['license'] == 'unknown'


def test_bad_audio_is_not_published_and_metadata_is_validated_first(tmp_path):
    with pytest.raises(ValueError):
        media_store.import_media(tmp_path, 'fake.mp3', b'not audio')
    with pytest.raises(ValueError):
        media_store.import_media(tmp_path, 'room.wav', wave_bytes(), {'license': []})
    assert media_store.library(tmp_path) == []
    assert not list(tmp_path.rglob('*.part*'))


def test_audio_extension_must_match_probed_container_and_codec():
    mp3 = {'streams': [{'codec_type': 'audio', 'codec_name': 'mp3'}],
           'format': {'format_name': 'mp3', 'duration': '2'}}
    assert media_store._readable_media(mp3, '.mp3')
    assert not media_store._readable_media(mp3, '.wav')
    mp3['format']['duration'] = 'nan'
    assert not media_store._readable_media(mp3, '.mp3')


def test_legacy_image_without_metadata_has_no_fabricated_source(tmp_path):
    folder = tmp_path/'assets/support'
    folder.mkdir(parents=True)
    (folder/'legacy.png').write_bytes(b'existing')
    rows = media_store.library(tmp_path)
    assert rows[0]['kind'] == 'image'
    assert [rows[0][key] for key in ('source', 'credit', 'license')] == ['unknown'] * 3
