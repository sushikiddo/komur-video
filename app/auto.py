"""Sunucu tarafı otomatik video akışı durum makinesi (app/draft/auto.json)."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import threading
import time

import build
import composition_preview
import visuals
from app.core import localize_voice
from app.local_voice import VOICES, normalize_voice
import draft_store
import production
from app import procs

STEPS = ("writing", "preview", "awaiting_voice", "rendering", "done")
VALID_STATES = (*STEPS, "idle", "blocked", "error", "cancelled")
MIDWAY_STATES = ("writing", "preview", "rendering")


def _now_hhmm() -> str:
    return time.strftime("%H:%M")


def _summarize_changes(changes: object) -> str:
    if not isinstance(changes, list) or not changes:
        return "denetimden geçti"
    parts: list[str] = []
    for item in changes[:3]:
        if isinstance(item, dict):
            why = str(item.get("why") or "").strip()
            field = str(item.get("field") or "").strip()
            scene = str(item.get("scene") or "").strip()
            if why:
                parts.append(f"{scene}: {why}" if scene else why)
            elif field:
                parts.append(f"{scene}.{field}" if scene else field)
        elif isinstance(item, str) and item.strip():
            parts.append(item.strip())
    return "; ".join(parts) if parts else "denetimden geçti"


class AutoFlow:
    def __init__(self, pipe) -> None:
        self.pipe = pipe
        self._guard = threading.RLock()
        self._cancel_requested = False
        self._state: dict = self._empty_state()
        self.restore()

    @staticmethod
    def _empty_state() -> dict:
        return {
            "state": "idle",
            "step": "",
            "idea": "",
            "voice": normalize_voice(None),
            "history": [],
            "preview_url": "",
            "characters": 0,
            "message": "",
            "draft_hash": "",
        }

    @property
    def _file(self) -> Path:
        return self.pipe.draft_dir / "auto.json"

    def _draft_hash(self) -> str:
        path = self.pipe.draft_dir / "scenes.json"
        if not path.is_file():
            return ""
        try:
            return hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            return ""

    def _is_stale_locked(self) -> bool:
        if self._state.get("state") != "awaiting_voice":
            return False
        saved_hash = self._state.get("draft_hash") or ""
        return bool(saved_hash) and self._draft_hash() != saved_hash

    def _persist_locked(self) -> None:
        payload = {
            "state": self._state["state"],
            "step": self._state["step"],
            "idea": self._state["idea"],
            "voice": self._state["voice"],
            "history": copy.deepcopy(self._state["history"]),
            "preview_url": self._state["preview_url"],
            "characters": self._state["characters"],
            "message": self._state["message"],
            "stale": self._is_stale_locked(),
            "draft_hash": self._state.get("draft_hash", ""),
        }
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        draft_store._atomic(self._file, data)

    def _add_history_locked(self, step: str, note: str) -> None:
        self._state["history"].append({"step": step, "at": _now_hhmm(), "note": note})

    def _set_state(self, state: str, step: str, message: str = "", *, note: str | None = None) -> None:
        with self._guard:
            self._state["state"] = state
            self._state["step"] = step
            self._state["message"] = message
            if note is not None:
                self._add_history_locked(step or state, note)
            self._persist_locked()

    def snapshot(self) -> dict:
        with self._guard:
            return {
                "state": self._state["state"],
                "step": self._state["step"],
                "idea": self._state["idea"],
                "voice": self._state["voice"],
                "history": copy.deepcopy(self._state["history"]),
                "preview_url": self._state["preview_url"],
                "characters": self._state["characters"],
                "message": self._state["message"],
                "stale": self._is_stale_locked(),
            }

    def restore(self) -> None:
        with self._guard:
            self._state = self._empty_state()
            path = self._file
            if not path.is_file():
                return
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return
            if not isinstance(raw, dict):
                return
            state = raw.get("state")
            if state not in VALID_STATES:
                return
            self._state.update({
                "state": state,
                "step": str(raw.get("step") or ""),
                "idea": str(raw.get("idea") or ""),
                "voice": normalize_voice(raw.get("voice") or (self.pipe._status.get("draft") or {}).get("voice")),
                "history": list(raw.get("history")) if isinstance(raw.get("history"), list) else [],
                "preview_url": str(raw.get("preview_url") or ""),
                "characters": int(raw.get("characters") or 0),
                "message": str(raw.get("message") or ""),
                "draft_hash": str(raw.get("draft_hash") or ""),
            })
            if state in MIDWAY_STATES:
                self._state["state"] = "error"
                self._state["message"] = "Sunucu yeniden başladı, iş yarıda kaldı; yeniden dene."
                try:
                    self._persist_locked()
                except OSError:
                    pass

    def _dispatch(self, fn) -> None:
        def worker() -> None:
            try:
                fn()
            except Exception as exc:
                with self._guard:
                    step = self._state.get("step") or "writing"
                self._set_state("error", step, f"Beklenmeyen hata: {exc}", note=str(exc))
            finally:
                self.pipe.lock.release()

        if self.pipe.sync:
            worker()
        else:
            threading.Thread(target=worker, daemon=True).start()

    def start(self, idea: str, *, voice: str | None = None) -> dict:
        if voice is not None and (not isinstance(voice, str) or voice not in VOICES):
            return {"ok": False, "message": "Listeden bir ses seç."}
        voice = self.pipe.voice_preference() if voice is None else voice
        clean_idea = str(idea or "").strip()
        if not clean_idea:
            return {"ok": False, "message": "Fikir boş."}
        if not self.pipe.lock.acquire(blocking=False):
            return {"ok": False, "message": "meşgul"}

        try:
            draft_path = self.pipe.draft_dir / "scenes.json"
            if draft_path.is_file():
                try:
                    draft_store.remember(draft_path, "Otomatik akış öncesi yedek")
                except (OSError, ValueError):
                    pass

            with self._guard:
                self._cancel_requested = False
                self._state = self._empty_state()
                self._state["state"] = "writing"
                self._state["step"] = "writing"
                self._state["idea"] = clean_idea
                self._state["voice"] = voice
                self._add_history_locked("writing", f"Fikir seçildi: {clean_idea[:120]}")
                self._persist_locked()
        except Exception:
            self.pipe.lock.release()
            raise

        self._dispatch(lambda: self._run_from_writing(clean_idea))
        return {"ok": True, "message": ""}

    def _run_from_writing(self, idea: str) -> None:
        try:
            self.pipe._run_write(idea, voice=self._state["voice"])
        finally:
            # Runner saklayıp geri koyar; yarıda kalan saklamayı yalnız başka Gemini işi yokken geri al.
            if not procs.gemini_busy():
                procs.restore_secrets()

        if self._cancel_requested:
            self._set_state("cancelled", "writing", "Akış durduruldu.", note="Durduruldu")
            return

        st = self.pipe._status
        errors = list(st.get("errors") or [])
        if errors:
            first = str(errors[0])
            self._set_state("blocked", "writing", first, note=first)
            return

        if st.get("state") == "error":
            msg = str(st.get("message") or "Senaryo yazımında hata oluştu.")
            self._set_state("error", "writing", msg, note=msg)
            return

        note = _summarize_changes(st.get("changes"))
        with self._guard:
            self._add_history_locked("writing", note)
            self._persist_locked()

        self._run_preview_step()

    def _run_preview_step(self, *, retry_visuals: bool = False) -> None:
        self._set_state("preview", "preview", "")
        if self._cancel_requested:
            self._set_state("cancelled", "preview", "Akış durduruldu.", note="Durduruldu")
            return

        draft_path = self.pipe.draft_dir / "scenes.json"
        try:
            draft = json.loads(draft_path.read_text(encoding="utf-8"))
            if not isinstance(draft, dict):
                raise ValueError("Taslak geçerli bir JSON nesnesi değil.")
        except (OSError, ValueError) as exc:
            msg = f"Taslak okunamadı: {exc}"
            self._set_state("error", "preview", msg, note=msg)
            return

        if retry_visuals and visuals.missing_images(draft):
            try:
                visuals.prepare(self.pipe.root, draft, force_retry=True)
            except (OSError, ValueError) as exc:
                msg = f"Görseller yeniden denenemedi: {exc}"
                self._set_state("error", "preview", msg, note=msg)
                return
            saved = self.pipe._save_draft_locked(draft)
            if not saved.get("ok"):
                msg = str(saved.get("message") or "Taslak kaydedilemedi.")
                self._set_state("error", "preview", msg, note=msg)
                return

        # Görseller eksikse üretimden önce dur.
        if missing := visuals.missing_images(draft):
            msg = (f"{len(missing)} sahnenin görseli alınamadı ({', '.join(missing)}). "
                   "Yeniden dene; Gemini ve ChatGPT görsel kotasını kontrol et.")
            self._set_state("blocked", "preview", msg, note=msg)
            return

        try:
            res = composition_preview.create(draft, self.pipe.root)
        except Exception as exc:
            msg = f"Sessiz prova hazırlanamadı: {exc}"
            self._set_state("error", "preview", msg, note=msg)
            return

        if not isinstance(res, dict) or not res.get("ok"):
            msg = str((res or {}).get("message") or "Sessiz prova hazırlanamadı.")
            self._set_state("error", "preview", msg, note=msg)
            return

        if self._cancel_requested:
            self._set_state("cancelled", "preview", "Akış durduruldu.", note="Durduruldu")
            return

        try:
            characters = len(build.voice_request(draft).get("text", ""))
        except (KeyError, TypeError, ValueError):
            characters = 0

        draft_hash = self._draft_hash()
        with self._guard:
            self._state["preview_url"] = str(res.get("url") or "")
            self._state["characters"] = characters
            self._state["voice"] = normalize_voice(draft.get("voice"))
            self._state["draft_hash"] = draft_hash
            self._state["state"] = "awaiting_voice"
            self._state["step"] = "awaiting_voice"
            self._state["message"] = ""
            self._add_history_locked("preview", f"Sessiz prova hazır ({characters} karakter)")
            self._persist_locked()

    def approve_voice(self, voice: str | None = None) -> dict:
        if voice is not None and (not isinstance(voice, str) or voice not in VOICES):
            return {"ok": False, "message": "Listeden bir ses seç."}
        if not self.pipe.lock.acquire(blocking=False):
            return {"ok": False, "message": "meşgul"}

        with self._guard:
            if self._state["state"] != "awaiting_voice":
                self.pipe.lock.release()
                return {"ok": False, "message": "Önce sessiz provayı hazırla."}
            stale = self._is_stale_locked()

        if stale:
            self._cancel_requested = False
            self._dispatch(self._run_preview_step)
            return {"ok": False, "message": "Metin değişmiş; prova yenileniyor."}

        try:
            draft_path = self.pipe.draft_dir / "scenes.json"
            check = self.pipe._check(draft_path, require_visual_plan=True)
            errors = list(check.get("errors") or [])
            if errors:
                self.pipe._status["errors"] = errors
                self.pipe._status["warnings"] = list(check.get("warnings") or [])
                first = str(errors[0])
                self._set_state("blocked", "awaiting_voice", first, note=first)
                self.pipe.lock.release()
                return {"ok": False, "message": first}

            draft = self.pipe._status.get("draft")
            if voice is not None and isinstance(draft, dict) and voice != draft.get("voice"):
                draft = localize_voice(draft, voice=voice)
                draft_store.save(draft_path, draft, "Otomatik üretim sesi")
                self.pipe._status["draft"] = draft
            with self._guard:
                self._state["voice"] = normalize_voice((draft or {}).get("voice"))

            self._cancel_requested = False
            self._set_state("rendering", "rendering", "")
        except Exception:
            self.pipe.lock.release()
            raise

        self._dispatch(self._run_render_step)
        return {"ok": True, "message": ""}

    def _run_render_step(self) -> None:
        self.pipe._run_render()
        st = self.pipe._status
        if st.get("state") == "done":
            video = str(st.get("video") or "")
            msg = str(st.get("message") or "Render ve kayıt tamamlandı.")
            self._set_state("done", "done", msg, note=video or "Tamamlandı")
        elif st.get("state") == "ready" and st.get("step") == "Durduruldu":
            msg = str(st.get("message") or "Üretim durduruldu; tamamlanan aşamalar korundu.")
            self._set_state("cancelled", "rendering", msg, note="Durduruldu")
        else:
            msg = str(st.get("message") or "Render işlemi başarısız oldu.")
            self._set_state("error", "rendering", msg, note=msg)

    def cancel(self) -> dict:
        with self._guard:
            state = self._state["state"]
        if state == "rendering":
            try:
                return production.cancel(self.pipe.root)
            except (OSError, ValueError) as exc:
                return {"ok": False, "message": str(exc)}
        if state in ("writing", "preview"):
            self._cancel_requested = True
            return {"ok": True, "message": "İptal istendi; mevcut adım bitince duracak."}
        if state == "awaiting_voice":
            self._set_state("cancelled", "awaiting_voice", "Akış durduruldu.", note="Durduruldu")
            return {"ok": True, "message": "Akış durduruldu."}
        return {"ok": False, "message": "Durdurulacak aktif otomatik akış yok."}

    def retry(self) -> dict:
        with self._guard:
            state = self._state["state"]
            step = self._state["step"]
            idea, voice = self._state["idea"], self._state["voice"]

        if state not in ("blocked", "error", "cancelled"):
            return {"ok": False, "message": "Yeniden denenecek durmuş bir akış yok."}

        if step in ("writing", ""):
            return self.start(idea, voice=voice)

        if not self.pipe.lock.acquire(blocking=False):
            return {"ok": False, "message": "meşgul"}

        self._cancel_requested = False
        if step == "rendering":
            self._set_state("rendering", "rendering", "")
            self._dispatch(self._run_render_step)
        else:
            self._dispatch(lambda: self._run_preview_step(retry_visuals=True))
        return {"ok": True, "message": ""}
