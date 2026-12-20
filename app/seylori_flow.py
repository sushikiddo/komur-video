"""Seylori üretimi. Kömür ile aynı iş kilidini, ayrı bir taslak alanını kullanır."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import threading
import time

import draft_store
from app.local_voice import VOICES, normalize_voice

MIDWAY = ("writing", "visuals", "rendering")
STOPPED = ("blocked", "error", "cancelled")


def _save(path: Path, data) -> None:
    draft_store._atomic(path, json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))


def _reject(message: str) -> dict:
    return {"ok": False, "message": message}


class SeyloriFlow:
    def __init__(self, pipe):
        self.pipe = pipe
        self.root = pipe.draft_dir / "seylori"
        self._file = self.root / "state.json"
        self._history = self.root / "gecmis.json"
        self._guard = threading.RLock()
        self._cancel = threading.Event()
        self._state = {"state": "idle", "step": "", "history": [], "message": ""}
        self.restore()

    def restore(self) -> None:
        with self._guard:
            try:
                data = json.loads(self._file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return
            if not isinstance(data, dict) or data.get("state") not in (*MIDWAY, *STOPPED, "awaiting_voice", "done"):
                return
            self._state.update(data)
            self._state["voice"] = normalize_voice(data.get("voice"))
            if data["state"] in MIDWAY:
                self._update("error", "Sunucu yeniden başladı. İş yarıda kaldı.", step=data["state"])

    def snapshot(self) -> dict:
        with self._guard:
            return copy.deepcopy(self._state)

    def _update(self, state: str, message: str, *, step=None, **fields) -> None:
        with self._guard:
            step = step or state
            self._state.update(fields, state=state, step=step, message=message)
            self._state["history"].append({"step": step, "at": time.strftime("%H:%M"), "note": message})
            _save(self._file, self._state)

    def _recent(self) -> list[dict]:
        if not self._history.exists():
            return []
        return json.loads(self._history.read_text(encoding="utf-8"))[-10:]

    def _folder(self) -> Path:
        from seylori.yazar import SLUG

        slug = self._state["slug"]
        if not SLUG.fullmatch(slug) or (self.root / slug).resolve() != self.root.resolve() / slug:
            raise ValueError("Çalışma klasörü geçersiz.")
        return self.root / slug

    def start(self, idea: str = "", hareket: bool = False, *, voice: str | None = None) -> dict:
        return self._launch("start", idea=idea.strip(), hareket=hareket, voice=voice)

    def approve_voice(self, voice: str | None = None) -> dict:
        return self._launch("approve", voice=voice)

    def retry(self) -> dict:
        return self._launch("retry")

    def _launch(self, action, *, idea="", hareket=False, voice=None) -> dict:
        if voice is not None and (not isinstance(voice, str) or voice not in VOICES):
            return _reject("Listeden bir ses seç.")
        if not self.pipe.lock.acquire(blocking=False):
            return _reject("meşgul")
        job = None
        try:
            with self._guard:
                state, step = self._state["state"], self._state["step"]
                if action == "retry" and state not in STOPPED:
                    return _reject("Yeniden denenecek bir iş yok.")
                if action == "approve" and state != "awaiting_voice":
                    return _reject("Ses onayı beklenmiyor.")
                if action == "start" and state == "awaiting_voice":
                    return _reject("Önce bekleyen sesi onayla veya işi iptal et.")

                self._cancel.clear()
                if action == "start" or (action == "retry" and step == "writing"):
                    if action == "retry":
                        idea, hareket = self._state["idea"], self._state["hareket"]
                        voice = self._state.get("voice")
                    chosen = self.pipe.voice_preference() if voice is None else voice
                    self._state = {"idea": idea, "hareket": hareket, "voice": chosen, "history": []}
                    self._update("writing", "Hikâye yazılıyor.")
                    job = self._write
                elif not self._unchanged():
                    msg = "Hikâye değişti. Yazımı yeniden başlat."
                    self._update("blocked", msg, step="writing")
                    return _reject(msg)
                elif action == "approve":
                    self._update("rendering", "Ses ve video hazırlanıyor.", voice=normalize_voice(voice or self._state.get("voice")))
                    job = self._render
                elif step == "visuals":
                    self._update("visuals", "Eksik görseller hazırlanıyor.")
                    job = self._visuals
                else:
                    # Yeniden denemede mevcut hikâye ve görselleri kullanıcı inceler.
                    self._update("awaiting_voice", "Ses onayı bekleniyor.")
                    return {"ok": True, "message": ""}
        finally:
            if job is None:
                self.pipe.lock.release()

        def worker():
            try:
                job()
            except SystemExit:
                self._update("error", "Ses alınamadı. VoiceStudio bağlantısını kontrol et.", step="rendering")
            except Exception as exc:
                self._update("error", str(exc) or "Üretim başarısız.", step=self._state["step"])
            finally:
                self.pipe.lock.release()

        if self.pipe.sync:
            worker()
        else:
            try:
                threading.Thread(target=worker, daemon=True).start()
            except RuntimeError:
                self.pipe.lock.release()
                self._update("error", "Üretim başlatılamadı.", step=self._state["step"])
                return _reject(self._state["message"])
        return {"ok": True, "message": ""}

    def _unchanged(self) -> bool:
        try:
            story = (self._folder() / "hikaye.json").read_bytes()
            return hashlib.sha256(story).hexdigest() == self._state["digest"]
        except (OSError, ValueError, KeyError):
            return False

    def _write(self):
        from seylori import uretim, yazar

        topics = [{"baslik": x["baslik"], "dusunur": x["dusunur"]} for x in self._recent()]
        with tempfile.TemporaryDirectory(prefix="seylori-yazar-") as tmp:
            try:
                story = uretim.yaz(self._state["idea"], Path(tmp), topics)
            except yazar.DogrulamaHatasi as exc:
                self._update("blocked", str(exc), step="writing")
                return
        if self._cancelled():
            return
        slug = story["slug"]
        if not yazar.SLUG.fullmatch(slug):
            raise ValueError("Hikâye adı geçersiz.")
        # Aynı konuyla yeni bir iş eski ses ve görselleri devralmasın.
        folder = self.root / slug
        n = 2
        while folder.exists():
            folder = self.root / f"{slug}-{n}"
            n += 1
        folder.mkdir()
        story["slug"] = folder.name
        path = folder / "hikaye.json"
        _save(path, story)
        self._update("visuals", "Karakter kartı ve planlar hazırlanıyor.", slug=folder.name,
                     digest=hashlib.sha256(path.read_bytes()).hexdigest())
        self._visuals()

    def _visuals(self):
        from seylori import ses, uretim

        folder = self._folder()
        story = json.loads((folder / "hikaye.json").read_text(encoding="utf-8"))
        note = uretim.gorseller(folder, self._state["hareket"], cancel=self._cancel)
        urls = [f"/seylori-file/{folder.name}/gorsel/{p['id']}.png" for p in story["planlar"]]
        with self._guard:
            if self._cancelled():
                return
            self._update("awaiting_voice", note or "Ses onayı bekleniyor.", baslik=story["baslik"],
                         metin=story["metin"], kaynak=story["kaynak"], gorseller=urls,
                         characters=len(ses.spoken(story["metin"])))

    def _render(self):
        from seylori import gorsel, muzik_oneri, uretim

        folder = self._folder()
        previous = self._recent()
        # Müzik gömülmez: Seylori gibi müzik Instagram uygulamasında seçilir. Eski işten kalan parça da girmesin.
        for name in ("muzik.mp3", "muzik.json"):
            (folder / name).unlink(missing_ok=True)
        uretim.ses(folder, voice=self._state["voice"])
        if self._cancelled():
            return
        self._update("rendering", "Video birleştiriliyor.")
        uretim.render(folder)
        with self._guard:
            if self._cancelled():
                return
            video = str(uretim.teslim(folder, self.pipe.out_dir())["video"])
            oneriler = muzik_oneri.sec(gorsel.load(folder), [x.get("muzik_onerileri", []) for x in previous[-2:]])
            previous.append({"baslik": self._state["baslik"], "dusunur": self._state["kaynak"].split(",")[0].strip(),
                             "muzik_onerileri": [o["id"] for o in oneriler]})
            _save(self._history, previous[-10:])
            self._update("done", f"Video hazır. {video}", video=video, video_url=f"/video/{Path(video).name}",
                         muzik_onerileri=oneriler)

    def _cancelled(self) -> bool:
        if not self._cancel.is_set():
            return False
        self._update("cancelled", "Üretim durduruldu.", step=self._state["step"])
        return True

    def cancel(self) -> dict:
        with self._guard:
            state = self._state["state"]
            if state in MIDWAY:
                self._cancel.set()
                return {"ok": True, "message": "Bu adım bitince duracak."}
            if state == "awaiting_voice":
                self._update("cancelled", "Üretim durduruldu.", step=state)
                return {"ok": True, "message": "Üretim durduruldu."}
            return _reject("Durdurulacak bir iş yok.")
