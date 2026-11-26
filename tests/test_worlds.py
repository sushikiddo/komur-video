"""Görsel dünyalar: build.py'nin dünya seçimiyle HTML üretmesi."""

from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import build  # noqa: E402

FIX = PROJECT_ROOT / "tests" / "fixtures"


@pytest.fixture
def demo() -> dict:
    return json.loads((FIX / "demo_timed.json").read_text(encoding="utf-8"))


@pytest.fixture
def out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / ".build").mkdir()
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "TMP", tmp_path / ".build")
    return tmp_path


def make(cfg: dict, out: Path) -> str:
    build.build_html(copy.deepcopy(cfg), cfg["total"])
    return (out / "index.html").read_text(encoding="utf-8")


def test_gece_output_unchanged(demo, out):
    assert make(demo, out) == (FIX / "gece_golden.html").read_text(encoding="utf-8")


def test_world_gece_explicit_same(demo, out):
    demo["world"] = "gece"
    assert make(demo, out) == (FIX / "gece_golden.html").read_text(encoding="utf-8")


def test_unknown_world_raises(demo, out):
    demo["world"] = "yok"
    with pytest.raises(KeyError):
        make(demo, out)
