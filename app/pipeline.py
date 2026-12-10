from __future__ import annotations

import copy
import json
import os
import math
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time
import uuid

from app import core
from app import procs
import styles
import tones
import worlds
import build
import narration
import voice_cache
import storytelling
import supporting
import blocking
import engagement
import media_store
import direction
import brand
import editorial
import draft_store
import composition_preview
import check_scenes
import production
import delivery
import sfx
import channel
import draft_queue
import edge_preview
import visuals
from app import studio
from app.auto import AutoFlow, MIDWAY_STATES
from app.ideas import StudioAssistant

SHORT_PROMPT = "app/draft/task.md dosyasındaki görevi yap. Yalnızca app/draft/ altına yaz."


def slug_of(draft: dict | None) -> str | None:
    return draft.get("slug") if isinstance(draft, dict) else None


class Pipeline:
    def __init__(self, root: Path | str, sync: bool = False) -> None:
        self.root = Path(root)
        self.sync = sync
        self.lock = threading.Lock()
        self._preview_path = None
        self._banned_styles_cache: dict = {}  # NN -> son 3 videonun tarzları
        self._banned_cache: dict = {}  # NN -> son 10 videonun dünyaları (git'ten; status her saniye sorulur)
        self._titles_cache: dict = {}  # NN -> son 10 videonun başlıkları
        idea_file = self.draft_dir / "idea.txt"
        self.last_idea: str = idea_file.read_text(encoding="utf-8") if idea_file.exists() else ""

        draft_data = None
        draft_file = self.draft_dir / "scenes.json"
        if draft_file.exists():
            try:
                draft_data = json.loads(draft_file.read_text(encoding="utf-8"))
            except Exception:
                draft_data = None
        try:
            draft_store.remember(draft_file,'Açılan taslak')
        except (OSError,ValueError):
            pass

        self._status: dict = {
            "state": "ready" if isinstance(draft_data, dict) and draft_data.get("scenes") else "idle",
            "step": "",
            "started": None,
            "draft": draft_data,
            "changes": [],
            "warnings": [],
            "errors": [],
            "reverted": [],
            "message": "",
            "log": [],
            "video": None,
            "rendered_before": False,
            "out_ok": False,
            "dirty_scenes": False,
            "preview": {"state": "idle", "message": "", "version": 0},
        }
        self.helpers=StudioAssistant(self)
        self.auto = AutoFlow(self)

    @property
    def draft_dir(self) -> Path:
        return getattr(procs, "DRAFT", self.root / "app" / "draft")

    @property
    def prompts_dir(self) -> Path:
        return self.root / "app" / "prompts"

    def out_dir(self) -> Path:
        out_env = os.environ.get("KOMUR_OUT")
        if out_env:
            return Path(out_env)
        return self.root / "out"

    def read_committed(self) -> dict:
        try:
            res = subprocess.run(
                ["git", "show", "HEAD:scenes.json"],
                cwd=self.root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if res.returncode == 0 and res.stdout.strip():
                return json.loads(res.stdout)
        except Exception:
            pass
        return {}

    def read_git_log(self) -> str:
        try:
            res = subprocess.run(
                ["git", "log", "--format=%s", "-n", "200"],
                cwd=self.root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if res.returncode == 0:
                return res.stdout
        except Exception:
            pass
        return ""

    def check_dirty_scenes(self) -> bool:
        try:
            res = subprocess.run(
                ["git", "--no-optional-locks", "-c", "core.quotepath=false", "status", "--porcelain", "--", "scenes.json"],
                cwd=self.root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            return bool(res.stdout.strip())
        except Exception:
            return False

    def load_config(self) -> dict:
        cfg_path = self.root / "app" / "config.json"
        defaults = {
            "writer_model": "gemini-4-hydrogen-medium",
            "auditor_model": "gemini-4-neon-medium",
            "timeout": 600,
        }
        if cfg_path.exists():
            try:
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
                defaults.update(data)
            except Exception:
                pass
        return defaults

    @staticmethod
    def _nn_of(slug: str | None) -> int | None:
        m = re.match(r"(\d+)-", slug or "")
        return int(m.group(1)) if m else None

    def _banned(self, nn: int | None) -> list[str]:
        """Son 10 videonun dünyaları; yeniden render edilen videonun (nn) kendi dünyası hariç."""
        if nn in self._banned_cache:
            return self._banned_cache[nn]
        banned = core.recent_worlds(procs.video_commits(), 10, exclude_nn=nn)
        if banned:  # boş sonuç git hatası olabilir; önbelleğe yapıştırma, sonra yeniden dene
            self._banned_cache[nn] = banned
        return banned

    def _banned_styles(self, nn: int | None) -> list[str]:
        """Son 3 videonun anlatım tarzları (yoksa klasik); yeniden render edilen videonun (nn) kendisi hariç."""
        if nn in self._banned_styles_cache:
            return self._banned_styles_cache[nn]
        banned = core.recent_styles(procs.video_commits(), 3, exclude_nn=nn)
        if banned:  # boş sonuç git hatası olabilir; önbelleğe yapıştırma
            self._banned_styles_cache[nn] = banned
        return banned

    def _check(self, path: Path, *, require_visual_plan=False) -> dict:
        slug = title = None
        data = {}
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            slug, title = data.get("slug"), data.get("title")
        except Exception:
            pass
        nn = self._nn_of(slug)
        res = procs.run_check(path, banned=[], banned_styles=self._banned_styles(nn),
                              require_world=True, require_visual_plan=require_visual_plan)
        previous = []
        for subject, content in procs.video_commits():
            if content and not re.match(rf"\s*Video\s+{nn or -1}\s*:", subject):
                try:
                    previous.append(json.loads(content))
                except ValueError:
                    pass
        if isinstance(data, dict):
            res = dict(res)
            res["warnings"] = list(dict.fromkeys([*res.get("warnings", []), *narration.editorial_warnings(data, previous)]))
        if isinstance(title, str) and title.strip():
            similar = core.similar_titles(title, self._recent_titles(nn))
            if similar:
                res = dict(res)
                res["warnings"] = list(res.get("warnings", [])) + [
                    f"UYARI: Konu son videolardan birine çok benziyor: '{old}'. Daha somut, farklı bir açı seç."
                    for old in similar
                ]
        return res

    def _recent_titles(self, nn: int | None) -> list[str]:
        """Son 10 videonun başlıkları (git'ten); yeniden render edilen videonun (nn) kendisi hariç."""
        if nn in self._titles_cache:
            return self._titles_cache[nn]
        titles = core.recent_titles(procs.video_commits(), 10, exclude_nn=nn)
        if titles:
            self._titles_cache[nn] = titles
        return titles

    def has_active_work(self) -> bool:
        """Check worker state without building the studio status or reading its snapshots."""
        return (
            self.lock.locked()
            or self._status["preview"]["state"] == "running"
            or self.helpers.job["state"] == "running"
            or self.helpers.assistant["state"] == "running"
            or self.auto._state["state"] in MIDWAY_STATES
            or production.busy(self.root)
            or procs.gemini_busy()
        )

    def status(self) -> dict:
        st = copy.deepcopy(self._status)  # iş parçacığı listeleri değiştirirken güvenli kopya
        st["out_ok"] = self.out_dir().is_dir()
        banned = self._banned(self._nn_of(slug_of(st.get("draft"))))
        st["worlds"] = [{"id": w.id, "name": w.name, "allowed": True, 'recent':w.id in banned,
                         'recommended':w.id in brand.recommended_worlds()} for w in worlds.WORLDS.values()]
        st["styles"] = [{"id": x.id, "name": x.name} for x in styles.STYLES.values()]
        st["tones"] = [{"id": t, "tag": tones.TONES[t], "desc": tones.TONE_DESC[t]} for t in tones.TONES]
        st["dirty_scenes"] = self.check_dirty_scenes()
        st['story_options'] = {'series': storytelling.SERIES, 'beats': storytelling.BEATS,
                               'kinds': supporting.KINDS, 'models': supporting.MODELS, 'blocking': blocking.MODES}
        st['engagement'] = self.measurements()
        draft_path=self.draft_dir/'scenes.json'
        # The revision must describe this response's draft, even during a disk save.
        st['draft_revision']=draft_store.revision_of(st['draft']) if isinstance(st.get('draft'),dict) else None
        st['history']={'revisions':draft_store.versions(draft_path)}
        st['readiness']=editorial.review(st.get('draft') or {})
        st['brand']=brand.summary()
        st['direction_options']={'sets':direction.SETS,'props':direction.PROPS,'actions':direction.ACTIONS,
                                 'emotions':direction.EMOTIONS,'shots':direction.SHOTS}
        st['studio']=studio.snapshot(self,st.get('draft'))
        st['ideas']=self.helpers.snapshot()
        st['assistant']=copy.deepcopy(self.helpers.assistant)
        try:
            st['queue']=draft_queue.list_slots(self.root)
        except (OSError,ValueError):
            st['queue']=[]
        draft = st.get("draft")
        if isinstance(draft, dict) and not narration.validate(draft) and draft.get("engine") == "elevenlabs":
            st["preview"]["takes"] = voice_cache.list_takes(self.root / ".voice-cache", build.voice_request(draft))
        slug = st["draft"].get("slug") if st.get("draft") else None
        st["rendered_before"] = self._status.get("rendered_before", False) or bool(
            slug and (self.out_dir() / f"{slug}.mp4").exists()
        )
        st["auto"] = self.auto.snapshot()
        return st

    def ideas_status(self):
        return self.helpers.snapshot()

    def start_ideas(self,data):
        return self.helpers.start('ideas',data)

    def favorite_idea(self,data):
        return self.helpers.favorite(data)

    def start_assistant(self,data):
        return self.helpers.start('assistant',data)

    def retry_visuals(self):
        if not self.lock.acquire(blocking=False):
            return {'ok': False, 'message': 'meşgul'}
        try:
            draft = copy.deepcopy(self._status.get('draft'))
            if not isinstance(draft, dict) or not draft.get('scenes'):
                return {'ok': False, 'message': 'Önce bir taslak hazırla.'}
            logs = []
            warnings = visuals.prepare(self.root, draft, lambda msg: logs.append(msg), force_retry=True)
            saved = self._save_draft_locked(draft)
            if not saved.get('ok'):
                return saved
            return {'ok': True, 'warnings': warnings, 'logs': logs, 'message': 'Gemini görselleri yenilendi.' if not warnings else 'Bazı sahnelerde animasyon yedeği kullanıldı.'}
        except (OSError, ValueError) as exc:
            return {'ok': False, 'message': str(exc)}
        finally:
            self.lock.release()

    def free_preview_file(self) -> Path | None:
        path = self.root / '.build' / 'free-preview.mp3'
        return path if path.is_file() else None

    def preview_free(self, data: dict | None = None) -> dict:
        if not self.lock.acquire(blocking=False):
            return {'ok': False, 'message': 'meşgul'}
        try:
            draft = copy.deepcopy(self._status.get('draft'))
            if not isinstance(draft, dict) or not draft.get('scenes'):
                return {'ok': False, 'message': 'Önce bir taslak hazırla.'}
            voice = (data or {}).get('voice', edge_preview.DEFAULT_VOICE)
            rate = (data or {}).get('rate', '+4%')
            target = self.root / '.build' / 'free-preview.mp3'
            res = edge_preview.synthesize(draft, target, voice=voice, rate=rate)
            return {
                'ok': True,
                'url': f'/preview-free.mp3?t={int(time.time() * 1000)}',
                'duration': res['duration'],
                'word_count': res['word_count'],
                'voice_label': res['voice_label'],
                'credits_used': 0,
                'message': f"Ücretsiz prova hazır ({res['duration']} sn · {res['word_count']} kelime · 0 kredi).",
            }
        except (OSError, ValueError, RuntimeError) as exc:
            return {'ok': False, 'message': f'Ücretsiz prova hazırlanamadı: {exc}'}
        finally:
            self.lock.release()

    def queue_save(self, data: dict | None = None) -> dict:
        if not self.lock.acquire(blocking=False):
            return {'ok': False, 'message': 'meşgul'}
        try:
            draft = copy.deepcopy(self._status.get('draft'))
            if not isinstance(draft, dict) or not draft.get('scenes'):
                return {'ok': False, 'message': 'Kuyruğa kaydetmek için açık bir taslak gerekli.'}
            slot_id = (data or {}).get('id')
            res = draft_queue.save_slot(self.root, draft, idea=self.last_idea, slot_id=slot_id)
            return {**res, 'message': 'Taslak kuyruğa kaydedildi.'}
        except (OSError, ValueError) as exc:
            return {'ok': False, 'message': str(exc)}
        finally:
            self.lock.release()

    def queue_load(self, slot_id: str) -> dict:
        if not self.lock.acquire(blocking=False):
            return {'ok': False, 'message': 'meşgul'}
        try:
            loaded = draft_queue.load_slot(self.root, slot_id)
            draft_file = self.draft_dir / 'scenes.json'
            if draft_file.exists():
                try:
                    draft_store.remember(draft_file, 'Kuyruk geçişi öncesi yedek')
                except (OSError, ValueError):
                    pass
            saved = self._save_draft_locked(loaded['draft'])
            if not saved.get('ok'):
                return saved
            if loaded.get('idea'):
                self.last_idea = loaded['idea']
                (self.draft_dir / 'idea.txt').write_text(loaded['idea'], encoding='utf-8')
            return {'ok': True, 'title': loaded['title'], 'slots': draft_queue.list_slots(self.root), 'message': f"Taslak yüklendi: {loaded['title']}"}
        except (OSError, ValueError) as exc:
            return {'ok': False, 'message': str(exc)}
        finally:
            self.lock.release()

    def queue_delete(self, slot_id: str) -> dict:
        if not self.lock.acquire(blocking=False):
            return {'ok': False, 'message': 'meşgul'}
        try:
            res = draft_queue.delete_slot(self.root, slot_id)
            return {**res, 'message': 'Taslak kuyruktan silindi.'}
        except (OSError, ValueError) as exc:
            return {'ok': False, 'message': str(exc)}
        finally:
            self.lock.release()

    def studio_action(self,name,data,*,port=8765):
        return studio.action(self,name,data,port=port)

    def stage_backup(self,data):
        return studio.stage_backup(self,data)

    def _restore_draft(self, snapshot: bytes | None) -> None:
        draft_path = self.draft_dir / "scenes.json"
        if snapshot is not None:
            draft_path.write_bytes(snapshot)
            try:
                self._status["draft"] = json.loads(snapshot.decode("utf-8"))
            except Exception:
                self._status["draft"] = None
        else:
            if draft_path.exists():
                draft_path.unlink(missing_ok=True)
            self._status["draft"] = None

    def _fail(self, message: str) -> None:
        self._status["state"] = "error"
        self._status["step"] = "Hata"
        self._status["message"] = message

    def _snapshot(self) -> tuple[set[str], dict[str, bytes]]:
        """Gemini öncesi: git durumu + zaten değişmiş takipli dosyaların yedeği."""
        return procs.git_snapshot(), procs.backup_dirty()

    def _record_reverted(self, snap: tuple[set[str], dict[str, bytes]]) -> None:
        git_before, dirty_backup = snap
        reverted = procs.revert_outside_draft(git_before) + procs.restore_dirty(dirty_backup)
        for p in reverted:
            if p not in self._status["reverted"]:
                self._status["reverted"].append(p)

    def save_draft(self, scenes: dict, *, base_revision=None) -> dict:
        if not self.lock.acquire(blocking=False):
            return {"ok": False, "message": "meşgul"}
        try:
            if base_revision is not None and (not isinstance(base_revision,str) or base_revision!=draft_store.revision(self.draft_dir/'scenes.json')):
                return {'ok':False,'conflict':True,'message':'Taslak başka bir sekmede değişti. Düzenlemen korunuyor; güncel sürümü kontrol et.'}
            return self._save_draft_locked(scenes)
        except (OSError,ValueError) as exc:
            return {'ok':False,'message':f'Taslak kaydedilemedi: {exc}'}
        finally:
            self.lock.release()

    def _save_draft_locked(self, scenes: dict) -> dict:
        scenes=check_scenes.public_config(scenes)
        committed = self.read_committed()
        fixed = core.apply_fixed(scenes, committed)
        if 'cover_at' in scenes:
            cover=scenes['cover_at']
            if type(cover) not in (int,float) or not math.isfinite(cover) or not 0<=cover<=600:
                return {'ok':False,'errors':['Kapak zamanı 0–600 saniye arasında olmalı.'],'warnings':[],'message':'Kapak zamanını düzelt.'}
            fixed['cover_at']=cover
        if 'cover_mode' in scenes:
            cmode=scenes['cover_mode']
            if cmode not in ('poster','frame'):
                return {'ok':False,'errors':['Kapak türü poster veya frame olmalı.'],'warnings':[],'message':'Kapak türünü düzelt.'}
            fixed['cover_mode']=cmode
        if 'visual_bible' in scenes:
            vb=scenes['visual_bible']
            if not isinstance(vb,str) or len(vb)>320:
                return {'ok':False,'errors':['Görsel dil en fazla 320 karakter metin olmalı.'],'warnings':[],'message':'Görsel dili kısalt.'}
            if vb.strip():
                fixed['visual_bible']=vb.strip()
            else:
                fixed.pop('visual_bible',None)
        synced = core.sync_say(fixed)
        delivery_errors = check_scenes.validate_scene_ids(synced.get('scenes')) + narration.validate(synced) + supporting.validate(synced, root=self.root) + blocking.validate(synced) + storytelling.validate(synced)[0] + direction.validate(synced) + delivery.validate(synced) + sfx.validate(synced,self.root)
        if delivery_errors:
            return {"ok": False, "errors": delivery_errors, "warnings": [], "message": "Anlatım ayarlarını düzelt."}
        old = self._status.get("draft")
        try:
            if isinstance(old, dict) and build.voice_request(old) != build.voice_request(synced):
                # A newly imported draft may already select a valid take for its new request.
                valid={take['id'] for take in voice_cache.list_takes(self.root/'.voice-cache',build.voice_request(synced))}
                if synced.get('voice_take') not in valid:
                    synced.pop("voice_take", None)
        except (KeyError, TypeError):
            synced.pop("voice_take", None)  # structural check below reports malformed scenes
        draft_path = self.draft_dir / "scenes.json"
        draft_path.parent.mkdir(parents=True, exist_ok=True)
        draft_store.save(draft_path,synced)

        check_res = self._check(draft_path)
        self._status["draft"] = synced
        self._status["errors"] = check_res.get("errors", [])
        self._status["warnings"] = check_res.get("warnings", [])
        self._status['state']='ready'
        self._status["preview"] = {"state": "idle", "message": "", "version": self._status["preview"]["version"]}
        return {**check_res,'draft_revision':draft_store.revision(draft_path)}

    def restore_draft(self, ident) -> dict:
        if not self.lock.acquire(blocking=False):return {'ok':False,'message':'meşgul'}
        try:
            data=draft_store.load(self.draft_dir/'scenes.json',ident)
            return self._save_draft_locked(data)
        except (OSError,ValueError) as exc:return {'ok':False,'message':str(exc)}
        finally:self.lock.release()

    def visual_preview(self) -> dict:
        if not self.lock.acquire(blocking=False):return {'ok':False,'message':'meşgul'}
        try:
            data=json.loads((self.draft_dir/'scenes.json').read_text(encoding='utf-8'))
            return composition_preview.create(data,self.root)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            return {'ok':False,'message':f'Görsel önizleme hazırlanamadı: {exc}'}
        finally:self.lock.release()

    def take_file(self,ident):
        if not isinstance(ident,str) or not re.fullmatch(r'[a-f0-9]{32}',ident):return None
        data=self._status.get('draft')
        if not isinstance(data,dict) or narration.validate(data):return None
        try:
            request=build.voice_request(data)
            if ident not in {take['id'] for take in voice_cache.list_takes(self.root/'.voice-cache',request)}:return None
            return self.root/'.voice-cache'/voice_cache.request_key(request)/ident/'raw.mp3'
        except (KeyError,TypeError,ValueError):return None

    def select_hook(self, index: int) -> dict:
        if not self.lock.acquire(blocking=False):
            return {'ok': False, 'message': 'meşgul'}
        try:
            path = self.draft_dir / 'scenes.json'
            if not path.is_file():
                return {'ok': False, 'message': 'Önce bir senaryo hazırla.'}
            cfg = json.loads(path.read_text(encoding='utf-8'))
            return self._save_draft_locked(storytelling.choose_hook(cfg, index))
        except (ValueError, IndexError, TypeError) as exc:
            return {'ok': False, 'message': str(exc)}
        finally:
            self.lock.release()

    def measurements(self) -> dict:
        try:
            records = engagement.read_records(self.root / '.engagement' / 'metrics.json')
            used = {row['slug']: row['mechanism'] for row in channel.episodes(self.root)
                    if row.get('slug') and row.get('mechanism') in storytelling.MECHANISMS}
            hooks = [{**row, 'label': storytelling.MECHANISMS[row['mechanism']]}
                     for row in engagement.by_mechanism(records, used)]
            return {'records': records, 'summary': engagement.summarize(records), 'hooks': hooks, 'error': ''}
        except (ValueError, OSError) as exc:
            return {'records': [], 'summary': [], 'error': str(exc)}

    def save_measurement(self, record: dict) -> dict:
        if not self.lock.acquire(blocking=False):
            return {'ok': False, 'message': 'meşgul'}
        try:
            saved = engagement.save_record(self.root / '.engagement' / 'metrics.json', record)
            return {'ok': True, 'record': saved}
        except (ValueError, OSError) as exc:
            return {'ok': False, 'message': str(exc)}
        finally:
            self.lock.release()

    def upload_media(self, name: str, data: bytes,metadata=None) -> dict:
        if not self.lock.acquire(blocking=False):
            return {'ok': False, 'message': 'meşgul'}
        try:
            return {'ok': True, 'src': media_store.import_media(self.root, name, data,metadata=metadata)}
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            return {'ok': False, 'message': str(exc)}
        finally:
            self.lock.release()

    def start_write(self, idea: str) -> bool:
        if not self.lock.acquire(blocking=False):
            return False

        def worker():
            try:
                self._run_write(idea)
            except Exception as e:  # beklenmeyen hata: durum "çalışıyor"da takılı kalmasın
                self._fail(f"Beklenmeyen hata: {e}")
            finally:
                self.lock.release()

        if self.sync:
            worker()
        else:
            t = threading.Thread(target=worker, daemon=True)
            t.start()
        return True

    def start_rewrite(self) -> bool:
        if not self.last_idea.strip():
            return False
        return self.start_write(self.last_idea)

    def _run_write(self, idea: str) -> None:
        self.last_idea = idea
        self.draft_dir.mkdir(parents=True, exist_ok=True)
        (self.draft_dir / "idea.txt").write_text(idea, encoding="utf-8")
        self._status["state"] = "writing"
        self._status["step"] = "Taslak yazılıyor"
        self._status["started"] = time.time()
        self._status["message"] = ""
        self._status["changes"] = []
        self._status["warnings"] = []
        self._status["errors"] = []
        self._status["video"] = None
        self._status["reverted"] = []
        self._status["rendered_before"] = False

        cfg = self.load_config()
        writer_model = cfg.get("writer_model", "gemini-4-hydrogen-medium")
        auditor_model = cfg.get("auditor_model", "gemini-4-neon-medium")
        timeout = cfg.get("timeout", 600)

        committed = self.read_committed()
        git_log = self.read_git_log()
        current_slug = committed.get("slug", "")
        nn = core.next_number(self.out_dir(), git_log, current_slug)
        previous = core.previous_videos(self.out_dir(), git_log)
        for subject, content in procs.video_commits()[:10]:
            try:
                old = json.loads(content) if content else {}
                old_scenes = old.get("scenes", [])
                if old_scenes:
                    previous.append(f"{subject}: açılış={tones.strip_tags(old_scenes[0].get('text', ''))}; kapanış={tones.strip_tags(old_scenes[-1].get('text', ''))}")
            except (ValueError, AttributeError, TypeError, KeyError):
                pass
        self._banned_cache.clear()  # yeni video: git geçmişi değişmiş olabilir
        self._banned_styles_cache.clear()
        self._titles_cache.clear()
        self._status["preview"] = {"state": "idle", "message": "", "version": self._status["preview"]["version"]}
        banned = self._banned(nn)
        banned_styles = self._banned_styles(nn)
        allowed_styles = [(x.id, x.name, x.guide) for x in styles.STYLES.values() if x.id not in banned_styles]
        allowed = [(w.id, w.desc) for w in worlds.WORLDS.values()]

        writer_template = (self.prompts_dir / "writer.txt").read_text(encoding="utf-8")
        full_writer_prompt = core.writer_prompt(idea, nn, previous, writer_template, allowed, allowed_styles,root=self.root)
        measured = self.measurements()
        if measured['records']:
            full_writer_prompt += '\n\n' + engagement.training_summary(measured['records'])

        self.draft_dir.mkdir(parents=True, exist_ok=True)
        task_path = self.draft_dir / "task.md"
        task_path.write_text(full_writer_prompt, encoding="utf-8")

        draft_path = self.draft_dir / "scenes.json"
        draft_store.remember(draft_path,'Yeni senaryo öncesi')
        draft_snapshot = draft_path.read_bytes() if draft_path.exists() else None
        git_before = self._snapshot()

        code, out = procs.run_gemini(SHORT_PROMPT, model=writer_model, timeout=timeout)
        self._record_reverted(git_before)
        if code != 0:
            self._restore_draft(draft_snapshot)
            self._status["state"] = "error"
            self._status["step"] = "Hata"
            self._status["message"] = f"Yazar modeli çalıştırılamadı (kod {code}): {out.strip()}"
            return

        if not draft_path.exists():
            self._restore_draft(draft_snapshot)
            self._status["state"] = "error"
            self._status["step"] = "Hata"
            self._status["message"] = "Taslak dosyası (app/draft/scenes.json) oluşturulamadı."
            return

        try:
            draft_data = json.loads(draft_path.read_text(encoding="utf-8"))
            if not isinstance(draft_data, dict):
                raise ValueError("Taslak nesne değil")
        except Exception as e:
            self._restore_draft(draft_snapshot)
            self._status["state"] = "error"
            self._status["step"] = "Hata"
            self._status["message"] = f"Taslak geçerli bir JSON değil: {e}"
            return

        draft_data = core.apply_fixed(draft_data, committed)
        draft_data = core.sync_say(draft_data)
        draft_path.write_text(json.dumps(draft_data, ensure_ascii=False, indent=2), encoding="utf-8")
        self._status["draft"] = draft_data

        self._status["state"] = "checking"
        self._status["step"] = "Kural denetimi yapılıyor"
        check_res = self._check(draft_path,require_visual_plan=True)
        self._status["errors"] = check_res.get("errors", [])
        self._status["warnings"] = check_res.get("warnings", [])

        # Hata varsa bir kez repair
        if self._status["errors"]:
            self._status["state"] = "writing"
            self._status["step"] = "Taslak onarılıyor"
            repair_template = (self.prompts_dir / "repair.txt").read_text(encoding="utf-8")
            full_repair_prompt = core.repair_prompt(self._status["errors"], repair_template,root=self.root)
            task_path.write_text(full_repair_prompt, encoding="utf-8")

            draft_snapshot = draft_path.read_bytes() if draft_path.exists() else None
            git_before = self._snapshot()

            code, out = procs.run_gemini(SHORT_PROMPT, model=writer_model, timeout=timeout)
            self._record_reverted(git_before)
            if code != 0:
                self._restore_draft(draft_snapshot)
                self._status["state"] = "error"
                self._status["step"] = "Hata"
                self._status["message"] = f"Onarım modeli çalıştırılamadı (kod {code}): {out.strip()}"
                return

            if not draft_path.exists():
                self._restore_draft(draft_snapshot)
                self._status["state"] = "error"
                self._status["step"] = "Hata"
                self._status["message"] = "Onarım sonrası taslak dosyası bulunamadı."
                return

            try:
                draft_data = json.loads(draft_path.read_text(encoding="utf-8"))
                if not isinstance(draft_data, dict):
                    raise ValueError("Taslak nesne değil")
            except Exception as e:
                self._restore_draft(draft_snapshot)
                self._status["state"] = "error"
                self._status["step"] = "Hata"
                self._status["message"] = f"Onarılan taslak geçerli bir JSON değil: {e}"
                return

            draft_data = core.apply_fixed(draft_data, committed)
            draft_data = core.sync_say(draft_data)
            draft_path.write_text(json.dumps(draft_data, ensure_ascii=False, indent=2), encoding="utf-8")
            self._status["draft"] = draft_data

            self._status["state"] = "checking"
            self._status["step"] = "Onarım sonrası denetim yapılıyor"
            check_res = self._check(draft_path,require_visual_plan=True)
            self._status["errors"] = check_res.get("errors", [])
            self._status["warnings"] = check_res.get("warnings", [])

        # Denetçi adımı
        self._status["state"] = "auditing"
        self._status["step"] = "Senaryo denetleniyor"

        before_audit_data = json.loads(draft_path.read_text(encoding="utf-8"))
        audit_path = self.draft_dir / "audit.json"
        if audit_path.exists():
            try:
                audit_path.unlink(missing_ok=True)
            except Exception:
                pass

        auditor_template = (self.prompts_dir / "auditor.txt").read_text(encoding="utf-8")
        full_auditor_prompt = core.auditor_prompt(self._status["warnings"], auditor_template,root=self.root)
        task_path.write_text(full_auditor_prompt, encoding="utf-8")

        draft_snapshot = draft_path.read_bytes() if draft_path.exists() else None
        git_before = self._snapshot()

        code, out = procs.run_gemini(SHORT_PROMPT, model=auditor_model, timeout=timeout)
        if code != 0 and auditor_model != writer_model:
            self._restore_draft(draft_snapshot)
            self._record_reverted(git_before)
            self._status["message"] = "Denetçi modeli çalışmadı, varsayılan modelle denetlendi."

            draft_snapshot = draft_path.read_bytes() if draft_path.exists() else None
            git_before = self._snapshot()
            code, out = procs.run_gemini(SHORT_PROMPT, model=writer_model, timeout=timeout)

        self._record_reverted(git_before)
        if code != 0:
            self._restore_draft(draft_snapshot)
            self._status["state"] = "error"
            self._status["step"] = "Hata"
            self._status["message"] = f"Denetçi modeli çalıştırılamadı (kod {code}): {out.strip()}"
            return

        if not draft_path.exists():
            self._restore_draft(draft_snapshot)
            self._status["state"] = "error"
            self._status["step"] = "Hata"
            self._status["message"] = "Denetim sonrası taslak dosyası bulunamadı."
            return

        try:
            after_audit_data = json.loads(draft_path.read_text(encoding="utf-8"))
            if not isinstance(after_audit_data, dict):
                raise ValueError("Taslak nesne değil")
        except Exception as e:
            self._restore_draft(draft_snapshot)
            self._status["state"] = "error"
            self._status["step"] = "Hata"
            self._status["message"] = f"Denetlenen taslak geçerli bir JSON değil: {e}"
            return

        after_audit_data = core.apply_fixed(after_audit_data, committed)
        after_audit_data = core.sync_say(after_audit_data)
        draft_path.write_text(json.dumps(after_audit_data, ensure_ascii=False, indent=2), encoding="utf-8")
        self._status["draft"] = after_audit_data

        changes = None
        if audit_path.exists():
            try:
                loaded = json.loads(audit_path.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    changes = loaded
            except Exception:
                pass
        if changes is None:
            changes = core.diff_scenes(before_audit_data, after_audit_data)
        self._status["changes"] = changes

        self._status["state"] = "checking"
        self._status["step"] = "Son kontroller yapılıyor"
        final_check = self._check(draft_path,require_visual_plan=True)
        self._status["errors"] = final_check.get("errors", [])
        self._status["warnings"] = final_check.get("warnings", [])
        if not self._status['errors']:
            self._status["step"] = "Konuya özel görseller hazırlanıyor"

            def visual_progress(done, total):
                self._status["step"] = f"Konuya özel görseller hazırlanıyor ({done}/{total})"
            prepare_warnings = visuals.prepare(self.root, after_audit_data, self._status['log'].append,
                                               progress=visual_progress)
            draft_store.save(draft_path, after_audit_data, 'Otomatik görseller ve canlandırmalar hazırlandı')
            self._status['draft'] = after_audit_data
            post_check = self._check(draft_path, require_visual_plan=True)
            self._status["errors"] = post_check.get("errors", [])
            self._status["warnings"] = list(post_check.get("warnings", [])) + list(prepare_warnings or [])

        self._status["state"] = "ready"
        self._status["step"] = "Hazır"

    def preview_file(self) -> Path | None:
        """Son ses önizlemesi (.build/preview.mp3), yoksa None."""
        f = self._preview_path or self.root / ".build" / "preview.mp3"
        return f if f.is_file() else None

    def start_preview(self, options: dict | None = None) -> bool:
        """Yalnız inceleme ekranında ("ready"): taslağın ilk 2 sahnesinin sesini üretir. Ana durum değişmez;
        sonuç status()["preview"] içinde (state: running/ready/error, version: dosya sürümü)."""
        if not self.lock.acquire(blocking=False):
            return False
        draft_path = self.draft_dir / "scenes.json"
        if self._status.get("state") not in ("ready", "done") or not draft_path.exists():
            self.lock.release()
            return False
        options = options or {}
        try:
            data = json.loads(draft_path.read_text(encoding="utf-8"))
            n = len(data.get("scenes", []))
            start, end = options.get("start_scene", 0), options.get("end_scene", n)
            if (set(options) - {"mode", "start_scene", "end_scene", "new_take"} or
                options.get("mode", "final") not in ("final", "raw") or
                type(start) is not int or type(end) is not int or not 0 <= start < end <= n or
                type(options.get("new_take", False)) is not bool or narration.validate(data)):
                self.lock.release()
                return False
        except (ValueError, AttributeError, TypeError):
            self.lock.release()
            return False
        check = self._check(draft_path)
        if check.get("errors"):
            self._status["errors"] = check["errors"]
            self.lock.release()
            return False
        self._status["preview"] = {"state": "running", "message": "", "version": self._status["preview"]["version"]}

        def worker():
            try:
                self._run_preview(draft_path, options)
            except Exception as e:
                self._set_preview("error", f"Beklenmeyen hata: {e}")
            finally:
                self.lock.release()

        if self.sync:
            worker()
        else:
            threading.Thread(target=worker, daemon=True).start()
        return True

    def _set_preview(self, state: str, message: str = "") -> None:
        version = self._status["preview"]["version"] + (1 if state == "ready" else 0)
        self._status["preview"] = {"state": state, "message": message, "version": version}

    def _run_preview(self, draft_path: Path, options: dict | None = None) -> None:
        if procs.gemini_busy():
            return self._set_preview(
                "error", "Gemini şu an başka bir iş yapıyor ve .env'i geçici olarak sakladı; birkaç dakika sonra tekrar dene.")
        if not procs.restore_secrets():
            return self._set_preview("error", ".env dosyası bulunamadı.")
        tail: list[str] = []

        def keep(line: str) -> None:
            tail.append(line)
            del tail[:-5]

        preview_dir = self.root / ".build" / "previews" / uuid.uuid4().hex
        code = procs.run_preview(draft_path, keep, options, preview_dir=preview_dir)
        if code == 0:
            self._set_preview("ready")
            report_path = preview_dir / "preview.json"
            if report_path.is_file():
                report = json.loads(report_path.read_text(encoding="utf-8"))
                draft = json.loads(draft_path.read_text(encoding="utf-8"))
                if report.get("request_key") != voice_cache.request_key(build.voice_request(draft)):
                    return self._set_preview("error", "Taslak ses hazırlanırken değişti; tekrar dinle.")
                self._status["preview"].update(report)
                if report.get("take"):
                    draft["voice_take"] = report["take"]
                    draft_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
                self._status["draft"] = draft
                self._preview_path = preview_dir / "preview.mp3"
        else:
            self._set_preview("error", f"Ses önizlemesi başarısız (kod {code}). " + " ".join(tail[-3:]))

    def start_render(self) -> bool:
        if production.busy(self.root):return False
        if not self.lock.acquire(blocking=False):
            return False

        draft_path = self.draft_dir / "scenes.json"
        if not draft_path.exists():
            self.lock.release()
            return False
        # Her render öncesi taslağı yeniden denetle (yeniden başlatma sonrası hata listesi boş olabilir).
        check = self._check(draft_path)
        self._status["errors"] = check.get("errors", [])
        self._status["warnings"] = check.get("warnings", [])
        if self._status["errors"]:
            self.lock.release()
            return False

        def worker():
            try:
                self._run_render()
            except Exception as e:  # beklenmeyen hata: durum "render"da takılı kalmasın
                self._fail(f"Beklenmeyen hata: {e}")
            finally:
                self.lock.release()

        if self.sync:
            worker()
        else:
            t = threading.Thread(target=worker, daemon=True)
            t.start()
        return True

    def _run_render(self) -> None:
        self._status["state"] = "rendering"
        self._status["step"] = "Render başlatılıyor"
        self._status["started"] = time.time()
        self._status["message"] = ""
        self._status["log"] = []

        if procs.gemini_busy():
            # Saklanan gizli dosyaları çalışan Gemini'nin elinden geri alma; bitmesini bekle.
            self._status["state"] = "error"
            self._status["step"] = "Hata"
            self._status["message"] = (
                "Gemini şu an başka bir iş yapıyor ve gizli dosyaları (.env) geçici olarak sakladı. "
                "Birkaç dakika sonra Render'a tekrar bas."
            )
            return

        if not procs.restore_secrets():
            self._status["state"] = "error"
            self._status["step"] = "Hata"
            self._status["message"] = ".env dosyası bulunamadı."
            return

        draft_path = self.draft_dir / "scenes.json"
        root_scenes_path = self.root / "scenes.json"
        shutil.copy2(draft_path, root_scenes_path)

        def log_line(line: str) -> None:
            logs = self._status["log"]
            logs.append(line)
            if len(logs) > 40:
                self._status["log"] = logs[-40:]

        self._status["step"] = "Video render ediliyor"
        code = procs.run_render(log_line)

        if code == 0:
            try:
                effective=json.loads(root_scenes_path.read_text(encoding='utf-8'))
                draft_store.save(draft_path,effective,'Tamamlanan üretim: seçili ses ve varlıklar')
                self._status['draft']=effective
                manifests=delivery.list_outputs(self.root,self.out_dir())
                manifest=next((m for m in manifests if m.get('slug')==effective.get('slug') and m.get('ok')),None)
                if manifest:
                    channel.remember_episode(self.root,effective,{**manifest,'video':str(self.out_dir()/(effective['slug']+'.mp4'))},output_root=self.out_dir())
            except (OSError,ValueError,KeyError,TypeError) as exc:
                log_line('Çıktı hafızası güncellenemedi: '+str(exc))
            draft = self._status.get("draft")
            if not draft:
                try:
                    draft = json.loads(draft_path.read_text(encoding="utf-8"))
                except Exception:
                    draft = {}
            slug = draft.get("slug", "")
            title = draft.get("title", "")
            m = re.match(r"^(\d+)", slug)
            nn = int(m.group(1)) if m else 0

            # Video üretildi; commit başarısız olsa bile iş "tamamlandı" sayılır.
            try:
                procs.commit_video(nn, title)
                self._banned_cache.clear()
                self._banned_styles_cache.clear()
                self._titles_cache.clear()
                message = "Render ve kayıt tamamlandı."
            except Exception as e:
                message = f"Video hazır, ama git kaydı (commit) yapılamadı: {e}"
            video_file = str(self.out_dir() / f"{slug}.mp4")
            self._status["video"] = video_file
            self._status["rendered_before"] = True
            self._status["state"] = "done"
            self._status["step"] = "Tamamlandı"
            self._status["message"] = message
        elif code == 2:
            self._status.update(state='ready',step='Durduruldu',message='Üretim durduruldu; tamamlanan aşamalar korundu.')
        else:
            self._status["state"] = "error"
            self._status["step"] = "Hata"
            self._status["message"] = f"Render işlemi başarısız oldu (kod {code})."
            detail=next((line.partition('ValueError: ')[2] for line in reversed(self._status['log'])
                         if line.startswith('ValueError: ')), '')
            if detail:self._status['message']+=' '+detail
