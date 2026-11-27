import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import voice_cache


def test_takes_reuse_alternatives_and_selection_survive(tmp_path):
    calls = []
    def generate(path):
        calls.append(path)
        path.write_bytes(b'audio')
        return [{"w": "Merhaba", "s": 0, "e": .5}]
    request = {"text": "Merhaba", "voice": "Alp"}
    first = voice_cache.obtain(tmp_path, request, generate)
    assert voice_cache.obtain(tmp_path, request, generate)[0] == first[0]
    second = voice_cache.obtain(tmp_path, request, generate, fresh=True)
    assert second[0] != first[0] and len(calls) == 2
    assert voice_cache.obtain(tmp_path, request, generate, selected=first[0])[0] == first[0]
    assert len(voice_cache.list_takes(tmp_path, request)) == 2
    with pytest.raises(ValueError, match="değiş"):
        voice_cache.obtain(tmp_path, {**request,"text":"Başka"}, generate, selected=first[0])
    with pytest.raises(ValueError):
        voice_cache.obtain(tmp_path, request, generate, selected="../../secret")
    assert len(calls) == 2


def test_failed_generation_never_becomes_reusable(tmp_path):
    def fail(path):
        path.write_bytes(b'partial')
        raise RuntimeError('network')
    with pytest.raises(RuntimeError):
        voice_cache.obtain(tmp_path, {}, fail)
    assert voice_cache.list_takes(tmp_path, {}) == []
