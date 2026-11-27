"""Local user-entered metrics: honest denominators and durable storage."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engagement


def record(**changes):
    return dict(slug="01-konu", platform="youtube", test_id="ilk-test", variant="A", views=100, **changes)


def test_valid_schema_accepts_unknown_optional_metrics_and_replay():
    assert engagement.validate_record(record()) == []
    assert engagement.validate_record(record(avg_watch_seconds=40, duration_seconds=20)) == []
    assert engagement.validate_record({**record(), "views": 0, "completions": 0}) == []


@pytest.mark.parametrize("changes", [
    {"platform": "other"}, {"views": True}, {"views": -1}, {"views": 1.0},
    {"views": 10**16}, {"viewed_3s": 101}, {"completions": 101},
    {"shares": False}, {"saves": -1}, {"avg_watch_seconds": float("nan")},
    {"duration_seconds": float("inf")}, {"duration_seconds": 0},
    {"avg_watch_seconds": "12"}, {"viewed_3s": None}, {"slug": "../escape"},
    {"test_id": "../escape"}, {"test_id": ""}, {"variant": "x\nInjected"},
    {"variant": "x" * 121}, {"id": "../../bad"}, {"recorded_at": "not-a-date"},
    {"recorded_at": "2026-11-27\nignored"}, {"extra": "unrecognized"},
])
def test_rejects_bad_values(changes):
    errors = engagement.validate_record({**record(), **changes})
    assert errors and all(isinstance(e, str) for e in errors)


@pytest.mark.parametrize("bad", [None, [], "text", 1, {"views": 2}])
def test_rejects_bad_record_shapes(bad):
    assert engagement.validate_record(bad)


def test_summary_uses_only_supplied_metric_denominators_and_weights():
    rows = [record(viewed_3s=30, completions=20, shares=10, avg_watch_seconds=10, duration_seconds=20),
            {**record(), "views": 300, "viewed_3s": 210, "saves": 6,
             "avg_watch_seconds": 30, "duration_seconds": 20},
            {**record(), "views": 600}]
    result = engagement.summarize(rows)[0]
    assert result["record_count"] == 3 and result["views"] == 1000
    assert result["viewed_3s_rate"] == .6 and result["viewed_3s_views"] == 400
    assert result["completion_rate"] == .2 and result["completion_views"] == 100
    assert result["share_rate"] == .1 and result["share_views"] == 100
    assert result["save_rate"] == .02 and result["save_views"] == 300
    assert result["avg_watch_seconds"] == 25 and result["avg_watch_views"] == 400
    assert result["watch_ratio"] == 1.25 and result["watch_ratio_views"] == 400


def test_summary_preserves_zero_unknown_and_zero_denominator():
    assert engagement.summarize([]) == []
    unknown = engagement.summarize([record()])[0]
    assert unknown["viewed_3s"] is None and unknown["viewed_3s_rate"] is None
    assert unknown["avg_watch_seconds"] is None and unknown["watch_ratio"] is None
    zero = engagement.summarize([record(shares=0, saves=0)])[0]
    assert zero["share_rate"] == 0 and zero["save_rate"] == 0
    no_views = engagement.summarize([{**record(), "views": 0, "viewed_3s": 0,
                                    "avg_watch_seconds": 1, "duration_seconds": 2}])[0]
    assert no_views["viewed_3s"] == 0 and no_views["viewed_3s_rate"] is None
    assert no_views["avg_watch_seconds"] is None and no_views["watch_ratio"] is None


def test_watch_ratio_weights_individual_ratios_and_excludes_missing_duration():
    rows = [record(avg_watch_seconds=10, duration_seconds=10),
            {**record(), "views": 300, "avg_watch_seconds": 30, "duration_seconds": 60},
            record(avg_watch_seconds=20)]
    group = engagement.summarize(rows)[0]
    assert group["avg_watch_seconds"] == 24 and group["avg_watch_views"] == 500
    assert group["watch_ratio"] == .625 and group["watch_ratio_views"] == 400


def test_rejects_extreme_duration_that_would_make_derived_ratio_infinite():
    assert engagement.validate_record(record(avg_watch_seconds=1, duration_seconds=5e-324))


def test_summary_separates_platform_test_and_variant():
    rows = [record(), {**record(), "platform": "tiktok"},
            {**record(), "variant": "B"}, {**record(), "test_id": "ikinci"}]
    assert len(engagement.summarize(rows)) == 4


def test_training_feedback_reports_context_and_never_invents_unknown_metrics():
    assert engagement.training_summary([]) == ""
    text = engagement.training_summary([record(completions=25)])
    assert "youtube" in text and "ilk-test" in text and "A" in text
    assert "25.0%" in text and "100" in text
    assert "aynı platform" in text.lower() and "kazanan" not in text.lower()
    assert "3 sn: 0" not in text


def test_atomic_save_read_and_id_update(tmp_path):
    path = tmp_path / ".engagement" / "metrics.json"
    assert engagement.read_records(path) == []
    saved = engagement.save_record(path, record())
    assert re.fullmatch("[0-9a-f]{32}", saved["id"])
    assert saved["recorded_at"].endswith("+00:00")
    engagement.save_record(path, {**saved, "views": 200})
    assert engagement.read_records(path) == [{**saved, "views": 200}]
    assert not list(path.parent.glob("*.tmp"))
    with pytest.raises(ValueError):
        engagement.save_record(path, {**record(), "id": "f" * 32})


@pytest.mark.parametrize("contents", ["{", "{}", "null", "[{}]", "[NaN]", "[] trailing"])
def test_corrupt_storage_is_never_overwritten(tmp_path, contents):
    path = tmp_path / "metrics.json"
    path.write_text(contents, encoding="utf-8")
    with pytest.raises(ValueError):
        engagement.read_records(path)
    with pytest.raises(ValueError):
        engagement.save_record(path, record())
    assert path.read_text(encoding="utf-8") == contents


def test_duplicate_stored_ids_are_corrupt(tmp_path):
    path = tmp_path / "metrics.json"
    saved = engagement.save_record(path, record())
    path.write_text(json.dumps([saved, saved]), encoding="utf-8")
    with pytest.raises(ValueError):
        engagement.read_records(path)


def test_replace_failure_keeps_old_bytes_and_cleans_temp(tmp_path, monkeypatch):
    path = tmp_path / "metrics.json"
    engagement.save_record(path, record())
    before = path.read_bytes()
    def denied(*args):
        raise OSError("disk failure")
    monkeypatch.setattr(engagement.os, "replace", denied)
    with pytest.raises(OSError):
        engagement.save_record(path, record(shares=5))
    assert path.read_bytes() == before
    assert list(tmp_path.iterdir()) == [path]


def test_existing_writer_lock_fails_without_overwriting(tmp_path):
    path = tmp_path / "metrics.json"
    lock = path.with_suffix(path.suffix + ".lock")
    lock.write_text("other process", encoding="utf-8")
    with pytest.raises(ValueError, match="kilit"):
        engagement.save_record(path, record())
    assert lock.exists() and not path.exists()
