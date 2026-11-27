"""build.master_voice: eski komut aynen korunur; müzik/sfx varsa ffmpeg filtre grafiği kullanılır."""

from __future__ import annotations

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import build  # noqa: E402
import music  # noqa: E402
import sfx  # noqa: E402


def _capture(monkeypatch, tmp_path):
    cmds = []
    monkeypatch.setattr(build, "run", lambda *c: cmds.append([str(x) for x in c]))
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "_recent_music_ids", lambda slug: [])
    (tmp_path / "assets" / "sfx").mkdir(parents=True)
    for n in sfx.GAIN_DB:
        (tmp_path / "assets" / "sfx" / n).write_bytes(b"x")
    return cmds


def _scene(i, start):
    return {"id": f"s{i}", "start": start, "dur": 4.0, "speech": 3.0, "visual": "none"}


def test_old_config_keeps_exact_old_command(monkeypatch, tmp_path):
    cmds = _capture(monkeypatch, tmp_path)
    build.master_voice({"slug": "01-a", "scenes": [_scene(1, 0.0)]}, Path("x.mp3"), 9.0)
    assert cmds == [["ffmpeg", "-y", "-i", "x.mp3", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,apad=pad_dur=1.3",
                     "-ar", "44100", "-c:a", "aac", "-b:a", "160k", str(build.ASSETS / "voice.m4a")]]


def test_with_music_and_sfx(monkeypatch, tmp_path):
    cmds = _capture(monkeypatch, tmp_path)
    track = tmp_path / "assets" / "music" / "t.mp3"
    monkeypatch.setattr(music, "ensure_track", lambda *a, **k: track)
    monkeypatch.setattr(build, "duration", lambda p: 60.0)
    cfg = {"slug": "01-a", "music": {"mood": "x", "volume_db": -25}, "scenes": [_scene(1, 0.0), _scene(2, 4.0)]}
    build.master_voice(cfg, Path("x.mp3"), 9.0)
    cmd = cmds[0]
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "volume=-21.0dB" in graph  # -25 + PAUSE_LIFT_DB
    assert cmd.count("-i") == 2 + 3  # ses + müzik + pop, whoosh-short, chime
    assert f"atrim=start={music._num(music.start_offset('01-a', 60.0, 9.0))}" in graph


def test_failed_track_still_gets_sfx_only(monkeypatch, tmp_path):
    cmds = _capture(monkeypatch, tmp_path)
    monkeypatch.setattr(music, "ensure_track", lambda *a, **k: None)  # indirme başarısız
    cfg = {"slug": "01-a", "music": {"mood": "x"}, "scenes": [_scene(1, 0.0), _scene(2, 4.0)]}
    build.master_voice(cfg, Path("x.mp3"), 9.0)
    graph = cmds[0][cmds[0].index("-filter_complex") + 1]
    assert "sidechaincompress" not in graph and "adelay" in graph


def test_missing_sfx_file_is_skipped(monkeypatch, tmp_path):
    cmds = _capture(monkeypatch, tmp_path)
    (tmp_path / "assets" / "sfx" / "pop.mp3").unlink()
    cfg = {"slug": "01-a", "sfx": True, "scenes": [_scene(1, 0.0), _scene(2, 4.0)]}
    build.master_voice(cfg, Path("x.mp3"), 9.0)
    assert not any("pop.mp3" in c for c in cmds[0])
