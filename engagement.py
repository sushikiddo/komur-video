"""User-entered local metrics; no platform access or automatic success claims.

All rates are fractions. A metric's denominator includes only records supplying
that metric; None means unavailable, while 0 is an observed zero. The caller
owns the destination path (normally .engagement/metrics.json).
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import unicodedata
from uuid import uuid4

PLATFORMS = ("youtube", "instagram", "tiktok")
_COUNTS = ("views", "viewed_3s", "completions", "shares", "saves")
_FIELDS = {"id", "slug", "platform", "test_id", "variant", "recorded_at",
           "avg_watch_seconds", "duration_seconds", "source", "youtube_video_id",
           "period_start", "period_end", "watch_minutes", *_COUNTS}
_KEY = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,119}\Z")
_ID = re.compile(r"[0-9a-f]{32}\Z")
_MAX_COUNT = 10**12
_MAX_SECONDS = 604800
_MAX_RECORDS = 10000


def _safe_text(value, limit=120):
    return (isinstance(value, str) and 0 < len(value) <= limit
            and value == value.strip()
            and not any(unicodedata.category(c).startswith("C") for c in value))


def _count(value):
    return type(value) is int and 0 <= value <= _MAX_COUNT


def validate_record(record: dict) -> list[str]:
    """Return Turkish schema errors; optional metrics must be omitted if unknown."""
    if not isinstance(record, dict):
        return ["Ölçüm bir JSON nesnesi olmalı."]
    errors = []
    if any(key not in _FIELDS for key in record):
        errors.append("Ölçümde tanınmayan alan var.")
    for key in ("slug", "test_id"):
        value = record.get(key)
        if not isinstance(value, str) or not _KEY.fullmatch(value):
            errors.append(f"{key}: 1–120 harf, rakam, tire veya alt çizgi kullanın.")
    if not _safe_text(record.get("variant")):
        errors.append("variant: 1–120 karakterlik tek satır bir alternatif adı girin.")
    if record.get("platform") not in PLATFORMS:
        errors.append("platform: youtube, instagram veya tiktok seçin.")
    if "id" in record and (not isinstance(record["id"], str) or not _ID.fullmatch(record["id"])):
        errors.append("id: geçerli bir ölçüm kimliği olmalı.")
    for key in _COUNTS:
        if key == "views" or key in record:
            if not _count(record.get(key)):
                errors.append(f"{key}: 0 ile {_MAX_COUNT} arasında tam sayı girin.")
    for key in ("viewed_3s", "completions"):
        if _count(record.get(key)) and _count(record.get("views")) and record[key] > record["views"]:
            errors.append(f"{key}: aynı dönem için girilen views değerini aşamaz.")
    for key in ("avg_watch_seconds", "duration_seconds"):
        if key in record:
            value = record[key]
            if (type(value) not in (int, float) or not 0 <= value <= _MAX_SECONDS
                    or not math.isfinite(value) or (key == "duration_seconds" and value == 0)):
                errors.append(f"{key}: geçerli, sonlu bir saniye değeri girin (süre sıfırdan büyük olmalı).")
    if not errors and "avg_watch_seconds" in record and "duration_seconds" in record:
        if not math.isfinite(record["avg_watch_seconds"] / record["duration_seconds"]):
            errors.append("duration_seconds: izleme/süre oranı sonlu hesaplanabilmeli.")
    if "recorded_at" in record:
        value = record["recorded_at"]
        try:
            if not _safe_text(value, 40) or "T" not in value:
                raise ValueError
            stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                raise ValueError
        except (ValueError, TypeError, OverflowError):
            errors.append("recorded_at: saat dilimi içeren ISO tarih/saat girin.")
    imported = {"source", "youtube_video_id", "period_start", "period_end", "watch_minutes"}
    if imported.intersection(record):
        if (record.get("source") not in ("youtube_csv", "youtube_api")
                or record.get("platform") != "youtube"
                or not isinstance(record.get("youtube_video_id"), str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{11}", record["youtube_video_id"])):
            errors.append("İçe alma kaynağı veya YouTube video kimliği geçersiz.")
        try:
            start, end = record["period_start"], record["period_end"]
            if (not isinstance(start, str) or not isinstance(end, str)
                    or date.fromisoformat(start).isoformat() != start
                    or date.fromisoformat(end).isoformat() != end or start > end):
                raise ValueError
        except (KeyError, ValueError, TypeError):
            errors.append("Ölçüm dönemi geçerli YYYY-MM-DD başlangıç/bitiş tarihleri içermeli.")
        if "watch_minutes" in record:
            value = record["watch_minutes"]
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 10**15:
                errors.append("watch_minutes: sonlu ve negatif olmayan dakika değeri girin.")
    return errors


def save_import_batch(path: Path, batch: list[dict]) -> dict:
    """Validate all rows, then atomically upsert one measured video/period snapshot.

    CSV/API are alternative sources for the same snapshot. Different overlapping
    periods for the same YouTube video are refused rather than summed twice.
    Uses the very same process lock as manual save_record.
    """
    if not isinstance(batch, list) or len(batch) > _MAX_RECORDS:
        raise ValueError("İçe alma kayıt sınırı geçersiz.")
    keys = set()
    for row in batch:
        errors = validate_record(row)
        if errors or row.get("source") not in ("youtube_csv", "youtube_api") or "id" in row:
            raise ValueError("İçe alma satırı geçersiz. " + " ".join(errors))
        key = (row["youtube_video_id"], row["period_start"], row["period_end"])
        if key in keys:
            raise ValueError("Aynı video/dönem toplu veride yineleniyor.")
        keys.add(key)
    if not batch:
        return {"imported": 0, "updated": 0, "record_count": 0}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(path.suffix + ".lock")
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ValueError("Ölçüm dosyası kilitli; yeniden deneyin.") from exc
    temporary = None
    try:
        os.close(descriptor)
        records = read_records(path)
        imported = updated = 0
        for row in batch:
            index = None
            for i, existing in enumerate(records):
                if existing.get("youtube_video_id") != row["youtube_video_id"]:
                    continue
                if (existing["period_start"], existing["period_end"]) == (row["period_start"], row["period_end"]):
                    index = i
                elif existing["period_start"] <= row["period_end"] and row["period_start"] <= existing["period_end"]:
                    raise ValueError("Aynı video için çakışan ölçüm dönemi var; aynı dönemi güncelleyin.")
            values = {key: value for key, value in row.items() if key not in ("id", "recorded_at")}
            if index is not None:
                previous = {key: value for key, value in records[index].items() if key not in ("id", "recorded_at")}
                if values == previous:
                    continue
            saved = dict(values, recorded_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            if index is None:
                saved["id"] = hashlib.sha256(("youtube:" + ":".join((row["youtube_video_id"], row["period_start"], row["period_end"]))).encode()).hexdigest()[:32]
                if any(r["id"] == saved["id"] for r in records):
                    raise ValueError("İçe alma kimliği mevcut kayıtla çakışıyor.")
                records.append(saved)
                imported += 1
            else:
                saved["id"] = records[index]["id"]
                records[index] = saved
                updated += 1
        if len(records) > _MAX_RECORDS:
            raise ValueError("Ölçüm dosyası kayıt sınırına ulaştı.")
        if imported == 0 and updated == 0:
            return {"imported": 0, "updated": 0, "record_count": len(batch)}
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".metrics-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(records, stream, ensure_ascii=False, allow_nan=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        return {"imported": imported, "updated": updated, "record_count": len(batch)}
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)


def save_record(path: Path, record: dict) -> dict:
    """Append a new row or replace its existing id, under a fail-fast process lock.

    Raises ValueError for invalid input/storage, unknown update ids, or an active
    lock. OS errors propagate. A stale lock is never removed automatically.
    """
    errors = validate_record(record)
    if errors:
        raise ValueError(" ".join(errors))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(path.suffix + ".lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ValueError("Ölçüm dosyası kilitli; başka kayıt işlemi bitince yeniden deneyin.") from exc
    temporary = None
    try:
        os.close(fd)
        records = read_records(path)
        saved = dict(record)
        saved.setdefault("recorded_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        if "id" in saved:
            index = next((i for i, row in enumerate(records) if row["id"] == saved["id"]), None)
            if index is None:
                raise ValueError("Güncellenecek ölçüm kimliği bulunamadı.")
            records[index] = saved
        else:
            if len(records) >= _MAX_RECORDS:
                raise ValueError("Ölçüm dosyası kayıt sınırına ulaştı.")
            saved["id"] = uuid4().hex
            records.append(saved)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".metrics-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(records, stream, ensure_ascii=False, allow_nan=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        return saved
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)


def read_records(path: Path) -> list[dict]:
    """Read validated storage without mutations; corrupt data is never ignored."""
    path = Path(path)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except UnicodeError as exc:
        raise ValueError("Ölçüm dosyası UTF-8 olarak okunamadı; mevcut dosya korundu.") from exc
    try:
        records = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Ölçüm dosyası bozuk JSON içeriyor; mevcut dosya korundu.") from exc
    if not isinstance(records, list) or len(records) > _MAX_RECORDS:
        raise ValueError("Ölçüm dosyası geçerli bir kayıt listesi içermeli.")
    ids = set()
    imports = set()
    for row in records:
        errors = validate_record(row)
        if errors or "id" not in row or "recorded_at" not in row:
            raise ValueError("Ölçüm dosyasında geçersiz kayıt var; mevcut dosya korundu.")
        if row["id"] in ids:
            raise ValueError("Ölçüm dosyasında yinelenen kimlik var; mevcut dosya korundu.")
        ids.add(row["id"])
        if "source" in row:
            identity = (row["youtube_video_id"], row["period_start"], row["period_end"])
            if identity in imports:
                raise ValueError("Ölçüm dosyasında yinelenen video/dönem var; mevcut dosya korundu.")
            imports.add(identity)
    return records


def summarize(records: list[dict]) -> list[dict]:
    """Group only within platform/test/variant; rates use measured denominators."""
    groups = {}
    for record in records:
        errors = validate_record(record)
        if errors:
            raise ValueError(" ".join(errors))
        key = (record["platform"], record["test_id"], record["variant"])
        groups.setdefault(key, []).append(record)
    results = []
    for (platform, test_id, variant), rows in sorted(groups.items()):
        group = dict(platform=platform, test_id=test_id, variant=variant,
                     record_count=len(rows), views=sum(r["views"] for r in rows))
        minutes = [r for r in rows if "watch_minutes" in r]
        group["watch_minutes"] = sum(r["watch_minutes"] for r in minutes) if minutes else None
        group["watch_minutes_records"] = len(minutes)
        for field, prefix in (("viewed_3s", "viewed_3s"), ("completions", "completion"),
                              ("shares", "share"), ("saves", "save")):
            measured = [r for r in rows if field in r]
            numerator = sum(r[field] for r in measured) if measured else None
            denominator = sum(r["views"] for r in measured)
            group[field] = numerator
            group[prefix + "_views"] = denominator
            group[prefix + "_records"] = len(measured)
            group[prefix + "_rate"] = numerator / denominator if denominator else None
        watched = [r for r in rows if "avg_watch_seconds" in r]
        denominator = sum(r["views"] for r in watched)
        group["avg_watch_views"] = denominator
        group["avg_watch_records"] = len(watched)
        group["avg_watch_seconds"] = (sum(r["avg_watch_seconds"] * r["views"] for r in watched)
                                       / denominator if denominator else None)
        duration = [r for r in watched if "duration_seconds" in r]
        denominator = sum(r["views"] for r in duration)
        group["watch_ratio_views"] = denominator
        group["watch_ratio_records"] = len(duration)
        group["watch_ratio"] = (sum(r["avg_watch_seconds"] / r["duration_seconds"] * (r["views"] / denominator)
                                    for r in duration) if denominator else None)
        results.append(group)
    return results


def by_mechanism(records: list[dict], mechanisms: dict) -> list[dict]:
    """Compare hook mechanisms per platform, one snapshot (the most viewed) per video.

    Several periods of one video would otherwise be summed twice. Observational only.
    """
    best = {}
    for record in records:
        key = (record["platform"], record["slug"])
        if record["slug"] in mechanisms and (key not in best or record["views"] > best[key]["views"]):
            best[key] = record
    rows = summarize([{**r, "test_id": "kanca", "variant": mechanisms[r["slug"]]} for r in best.values()])
    return [{**row, "mechanism": row["variant"], "videos": row["record_count"]} for row in rows]


def training_summary(records: list[dict]) -> str:
    """Factual editorial input, not fine-tuning, causal proof, or a winner rank."""
    groups = summarize(records)
    if not groups:
        return ""
    lines = ["Kullanıcının yerel ölçümleri; yalnız aynı platform/test ve aynı ölçüm dönemi içinde yorumla. "
             "Eksik veri bilinmiyor; bu gözlemler nedensellik veya istatistiksel anlamlılık göstermez. "
             "İzleme/süre oranı tekrar izlemeyi içerebilir; doğrudan tekrar izleme sayısı değildir."]
    for group in groups[:30]:
        parts = [f"{group['platform']} / {group['test_id']} / {group['variant']}: "
                 f"{group['record_count']} kayıt, {group['views']} izlenme"]
        for prefix, label in (("viewed_3s", "3 sn"), ("completion", "tamamlama"),
                              ("share", "paylaşım"), ("save", "kaydetme")):
            rate = group[prefix + "_rate"]
            if rate is not None:
                parts.append(f"{label}: {rate:.1%} (payda {group[prefix + '_views']} izlenme)")
        if group["avg_watch_seconds"] is not None:
            parts.append(f"ortalama izleme {group['avg_watch_seconds']:.1f} sn "
                         f"(payda {group['avg_watch_views']} izlenme)")
        if group["watch_minutes"] is not None:
            parts.append(f"ölçülen toplam izlenme süresi {group['watch_minutes']:.1f} dk "
                         f"({group['watch_minutes_records']} kayıt)")
        if group["watch_ratio"] is not None:
            parts.append(f"izleme/süre {group['watch_ratio']:.2f} "
                         f"(payda {group['watch_ratio_views']} izlenme)")
        lines.append("; ".join(parts))
    if len(groups) > 30:
        lines.append(f"Özet sınırı: {len(groups) - 30} ek grup bu metne alınmadı.")
    return "\n".join(lines)
