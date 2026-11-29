"""Multi-draft project queue stored atomically under .studio/drafts/."""
from __future__ import annotations

import copy
from datetime import datetime
import json
from pathlib import Path
import re
import uuid

import check_scenes
import production

MAX_SLOTS = 30
_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def _folder(root: Path) -> Path:
    base = Path(root).resolve()
    folder = base / ".studio" / "drafts"
    if folder.is_symlink() or not folder.resolve().is_relative_to(base):
        raise ValueError("Taslak kuyruğu klasörü proje içinde olmalı.")
    return folder


def _slot_path(root: Path, slot_id: str) -> Path:
    if not isinstance(slot_id, str) or not _ID_RE.fullmatch(slot_id):
        raise ValueError("Geçersiz taslak kimliği.")
    folder = _folder(root)
    path = folder / f"{slot_id}.json"
    if path.is_symlink() or not path.resolve().is_relative_to(folder.resolve()):
        raise ValueError("Taslak yolu güvenli değil.")
    return path


def list_slots(root: Path) -> list[dict]:
    folder = _folder(root)
    if not folder.is_dir():
        return []
    items = []
    for path in folder.glob("*.json"):
        if path.is_symlink() or not _ID_RE.fullmatch(path.stem):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("draft"), dict):
            continue
        draft = data["draft"]
        items.append({
            "id": path.stem,
            "title": str(data.get("title") or draft.get("title") or "İsimsiz taslak")[:140],
            "slug": str(draft.get("slug") or "")[:120],
            "scene_count": len(draft.get("scenes") or []),
            "saved_at": str(data.get("saved_at") or ""),
            "world": str(draft.get("world") or "gece"),
        })
    items.sort(key=lambda x: x["saved_at"], reverse=True)
    return items


def save_slot(root: Path, draft: dict, *, idea: str = "", slot_id: str | None = None) -> dict:
    clean = check_scenes.public_config(draft)
    if not isinstance(clean, dict) or not isinstance(clean.get("scenes"), list) or not clean["scenes"]:
        raise ValueError("Kuyruğa kaydetmek için geçerli bir taslak gerekli.")
    folder = _folder(root)
    folder.mkdir(parents=True, exist_ok=True)
    existing = list_slots(root)
    if slot_id is None:
        if len(existing) >= MAX_SLOTS:
            raise ValueError(f"En fazla {MAX_SLOTS} taslak saklanabilir; önce birini sil.")
        slot_id = uuid.uuid4().hex
    path = _slot_path(root, slot_id)
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    payload = {
        "id": slot_id,
        "title": str(clean.get("title") or clean.get("slug") or "Taslak")[:140],
        "idea": str(idea or "")[:6000],
        "saved_at": now,
        "draft": copy.deepcopy(clean),
    }
    production.atomic_json(path, payload)
    return {"ok": True, "id": slot_id, "saved_at": now, "slots": list_slots(root)}


def load_slot(root: Path, slot_id: str) -> dict:
    path = _slot_path(root, slot_id)
    if not path.is_file():
        raise ValueError("Seçilen taslak bulunamadı.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("draft"), dict):
        raise ValueError("Kayıtlı taslak dosyası bozuk.")
    return {
        "id": slot_id,
        "title": str(data.get("title") or ""),
        "idea": str(data.get("idea") or ""),
        "draft": check_scenes.public_config(data["draft"]),
    }


def delete_slot(root: Path, slot_id: str) -> dict:
    path = _slot_path(root, slot_id)
    if not path.is_file():
        raise ValueError("Silinecek taslak bulunamadı.")
    path.unlink()
    return {"ok": True, "slots": list_slots(root)}
