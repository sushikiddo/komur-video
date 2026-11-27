"""Müzik: yasak listesi, seçim/önbellek (sahte komut), ffmpeg filtre grafiği (saf)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import zlib

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import music  # noqa: E402
import sfx  # noqa: E402
from app import core  # noqa: E402


def sj(mid=None, **kw):
    m = {"mood": "x"}
    if mid:
        m["id"] = mid
    return json.dumps({"music": m, **kw})


def test_recent_music_ids_from_committed_scenes():
    entries = [("Video 12: c", sj("c")), ("Video 11: b", sj("b")), ("Video 10: a", json.dumps({"title": "t"})),
               ("Video 09: z", sj("c"))]
    assert core.recent_music_ids(entries, 10) == ["c", "b"]
    assert core.recent_music_ids(entries, 10, exclude_nn=12) == ["b", "c"]
    assert core.recent_music_ids(entries, 1) == ["c"]


def test_offset_deterministic_and_bounded():
    a = music.start_offset("11-x", 60.0, 30.0)
    assert a == music.start_offset("11-x", 60.0, 30.0)
    assert 0 <= a <= 30.0
    assert a == (zlib.crc32(b"11-x") % 30000) / 1000
    assert music.start_offset("11-x", 20.0, 30.0) == 0.0  # parça kısa: döngü, başa sar


def test_ensure_track_fetches_and_writes_back(tmp_path):
    scenes = tmp_path / "scenes.json"
    scenes.write_text(json.dumps({"slug": "11-x", "music": {"mood": "calm"}}, indent=2) + "\n", encoding="utf-8")
    calls = []

    def fake(cmd, **kw):
        calls.append(cmd)
        mp3 = tmp_path / "assets" / "music" / "abc.mp3"
        mp3.parent.mkdir(parents=True)
        mp3.write_bytes(b"x")
        return subprocess.CompletedProcess(cmd, 0, json.dumps(
            {"id": "abc", "name": "N", "duration": 40, "path": str(mp3)}), "")

    cfg = json.loads(scenes.read_text(encoding="utf-8"))
    path = music.ensure_track(cfg, 25.0, scenes, recent_ids=["q", "r"], run=fake, root=tmp_path)
    assert path == tmp_path / "assets" / "music" / "abc.mp3"
    cmd = calls[0]
    assert cmd[cmd.index("--query") + 1] == "calm" and cmd[cmd.index("--exclude") + 1] == "q,r"
    assert cmd[cmd.index("--min-duration") + 1] == "25"
    saved = json.loads(scenes.read_text(encoding="utf-8"))["music"]
    assert saved == {"mood": "calm", "id": "abc", "name": "N"} and cfg["music"]["id"] == "abc"


def test_ensure_track_reuses_cached_file_without_fetch(tmp_path):
    (tmp_path / "assets" / "music").mkdir(parents=True)
    (tmp_path / "assets" / "music" / "abc.mp3").write_bytes(b"x")
    cfg = {"music": {"mood": "calm", "id": "abc"}}

    def boom(*a, **k):
        raise AssertionError("ağ çağrısı olmamalı")

    assert music.ensure_track(cfg, 20.0, tmp_path / "scenes.json", [], run=boom, root=tmp_path).name == "abc.mp3"


def test_ensure_track_failure_returns_none_with_warning(tmp_path, capsys):
    cfg = {"music": {"mood": "calm"}}
    bad = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "music_fetch: oops")  # noqa: E731
    assert music.ensure_track(cfg, 20.0, tmp_path / "s.json", [], run=bad, root=tmp_path) is None
    assert "UYARI" in capsys.readouterr().out

    def timeout(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1)

    assert music.ensure_track(cfg, 20.0, tmp_path / "s.json", [], run=timeout, root=tmp_path) is None
    assert music.ensure_track({}, 20.0, tmp_path / "s.json", [], root=tmp_path) is None  # müzik yok: sessiz


def test_mix_graph_voice_only_is_none():
    assert music.mix_graph(20.0, None, 0.0, 0.0, []) is None


def test_mix_graph_structure():
    g = music.mix_graph(20.0, 60.0, 5.0, -20.0, [("pop.mp3", 0.05, -14.0), ("chime.mp3", 12.3, -14.0)])
    assert "[1:a]atrim=start=5.0:end=25.0" in g
    assert "afade=t=in:st=0:d=0.8" in g and "afade=t=out:st=18.0:d=2.0" in g
    assert "sidechaincompress" in g and "[vk]" in g
    assert "adelay=50|50" in g and "adelay=12300|12300" in g
    assert g.count("amix=inputs=4") == 1  # ses + müzik + 2 efekt
    assert g.endswith("[out]") and "loudnorm=I=-14:TP=-1.5:LRA=11" in g


def test_mix_graph_loops_short_track_with_acrossfade():
    g = music.mix_graph(50.0, 20.0, 0.0, -20.0, [])
    assert "asplit=" in g and g.count("acrossfade") >= 2
    n = music.loop_count(50.0, 20.0)
    assert n * 20.0 - (n - 1) * music.LOOP_XFADE >= 50.0 > (n - 1) * 20.0 - (n - 2) * music.LOOP_XFADE
