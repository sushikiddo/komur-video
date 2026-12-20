"""Kömür Video uygulamasının yerel web sunucusu (yalnızca 127.0.0.1).

Çalıştırma: python -m app.server  (proje kökünden; "Video Yap.bat" bunu yapar)
"""
from __future__ import annotations

import json
import math
import mimetypes
import os
import re
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import monotonic
import composition_preview
import delivery
import project_archive
import source_fetch
from app.local_voice import LocalVoice, VOICES, normalize_voice

STATIC = Path(__file__).resolve().parent / "static"
PORT = 8765
REJECT_BODY_LIMIT = 64 * 1024
REJECT_BODY_TIMEOUT = .25
MEDIA_TYPES = {".mp4": "video/mp4", ".png": "image/png", ".mp3": "audio/mpeg", '.jpg':'image/jpeg', '.jpeg':'image/jpeg', '.webp':'image/webp', '.webm':'video/webm', '.mov':'video/quicktime','.m4a':'audio/mp4','.wav':'audio/wav','.srt':'text/plain; charset=utf-8','.vtt':'text/vtt; charset=utf-8','.zip':'application/zip'}


def _media_file(out_dir: Path, raw_name: str) -> Path | None:
    """Çıktı klasöründeki bir mp4/png'yi döner; klasör dışına çıkan her ad reddedilir."""
    name = urllib.parse.unquote(raw_name)
    if not name or "/" in name or "\\" in name or ".." in name:
        return None
    path = (out_dir / name).resolve()
    if path.parent != out_dir.resolve() or path.suffix.lower() not in MEDIA_TYPES or not path.is_file():
        return None
    return path


def _seylori_file(draft: Path, path: str) -> Path | None:
    match = re.fullmatch(r"/seylori-file/([a-z0-9]+(?:-[a-z0-9]+)*)/((?:gorsel/)?[A-Za-z0-9_-]+\.(?:png|jpg|mp4))",
                         urllib.parse.unquote(path))
    if not match:
        return None
    file = draft.resolve() / "seylori" / match[1] / match[2]
    try:
        if file.resolve() == file and file.is_file():
            return file
    except (OSError, RuntimeError):
        pass
    return None


def _idle_timeout() -> float:
    default_minutes = 15
    try:
        seconds = float(os.environ.get("KOMUR_IDLE_MINUTES", default_minutes)) * 60
    except ValueError:
        return default_minutes * 60
    return seconds if math.isfinite(seconds) and seconds >= 0 else default_minutes * 60


class QuietServer(ThreadingHTTPServer):
    """Tarayıcının kestiği bağlantı (yenileme, sekme kapama) hata dökümü basmasın."""
    DROPPED = (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)

    def __init__(self, address, handler, *, has_active_work):
        super().__init__(address, handler)
        self._has_active_work = has_active_work
        self._idle_seconds = _idle_timeout()
        self._last_request = monotonic()
        self._next_idle_check = self._last_request + self._idle_seconds
        self._request_lock = threading.Lock()
        self._active_requests = 0
        self._closing = False

    def process_request(self, request, client_address) -> None:
        if self._closing:
            self.shutdown_request(request)
            return
        self._last_request = monotonic()
        with self._request_lock:
            self._active_requests += 1
        try:
            super().process_request(request, client_address)
        except Exception:
            with self._request_lock:
                self._active_requests -= 1
            raise

    def process_request_thread(self, request, client_address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self._request_lock:
                self._active_requests -= 1

    def service_actions(self) -> None:
        if not self._idle_seconds or self._closing:
            return
        now = monotonic()
        if now < max(self._next_idle_check, self._last_request + self._idle_seconds):
            return
        self._next_idle_check = now + min(60, self._idle_seconds)

        # This runs on the same loop that dispatches requests. A handler can
        # finish during the check, but a new one cannot start.
        with self._request_lock:
            if self._active_requests:
                return
        try:
            if self._has_active_work():
                return
        except Exception:
            return  # Keep serving when a work probe cannot confirm it is safe to stop.

        self._closing = True
        print("Kömür Video boşta kaldığı için kapanıyor.", flush=True)
        # shutdown() has to run outside the serve_forever thread.
        threading.Thread(target=self.shutdown, daemon=True).start()

    def handle_error(self, request, client_address) -> None:
        import sys
        if isinstance(sys.exc_info()[1], self.DROPPED):
            return
        super().handle_error(request, client_address)


def make_server(pipeline, port: int = PORT) -> ThreadingHTTPServer:
    from app.share import Sharer

    root = getattr(pipeline, "root", Path(__file__).resolve().parent.parent)
    sharer = Sharer(root, lambda: pipeline.out_dir())
    local_voice = LocalVoice(root)

    def has_active_work() -> bool:
        return local_voice.lock.locked() or pipeline.has_active_work() or any(
            session["state"] == "working" for session in sharer.status().values()
        )

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:  # konsolu sessiz tut
            pass

        def end_headers(self):
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('X-Frame-Options','SAMEORIGIN')
            if urllib.parse.urlsplit(self.path).path=='/':
                self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; frame-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'")
            super().end_headers()

        def _local_host(self):
            port=self.server.server_address[1]
            return self.headers.get('Host') in (f'127.0.0.1:{port}',f'localhost:{port}')

        def _json(self, data: dict, code: int = 200) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _drain_rejected_body(self) -> None:
            """Avoid Windows resets when a small body follows rejected headers.

            The deadline is total, so a slow sender cannot restart the timeout
            with every byte. Large or invalid declared bodies are never read.
            """
            self.close_connection = True
            try:
                remaining = int(self.headers.get('Content-Length') or 0)
            except ValueError:
                return
            if not 0 < remaining <= REJECT_BODY_LIMIT:
                return
            previous_timeout = self.connection.gettimeout()
            deadline = time.monotonic() + REJECT_BODY_TIMEOUT
            try:
                while remaining:
                    budget = deadline - time.monotonic()
                    if budget <= 0:
                        break
                    self.connection.settimeout(budget)
                    chunk = self.rfile.read1(min(remaining, 8192))
                    if not chunk:
                        break
                    remaining -= len(chunk)
            except OSError:
                pass  # Incomplete/disconnected requests still receive the error if possible.
            finally:
                self.connection.settimeout(previous_timeout)

        def _reject_json(self, data: dict, code: int) -> None:
            self._drain_rejected_body()
            self._json(data, code)

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n <= 1024 * 1024:
                raise ValueError("JSON nesnesi bekleniyor; en fazla 1 MB.")
            data = json.loads(self.rfile.read(n).decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON nesnesi bekleniyor.")
            return data

        def do_GET(self) -> None:
            if not self._local_host():return self.send_error(403,'Local host required')
            path = urllib.parse.urlsplit(self.path).path
            if path == "/":
                body = (STATIC / "index.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif path == '/pilot/annem-nerede.mp4':
                pilot = pipeline.root / 'examples' / 'annem-nerede.mp4'
                if not pilot.is_file() or not pilot.resolve().is_relative_to(pipeline.root.resolve()):
                    return self.send_error(404)
                self._send_file(pilot)
            elif path == '/favicon.ico':
                self.send_response(204);self.end_headers()
            elif path in ('/static/studio.css','/static/studio.js','/static/release.js','/static/workflow.js','/static/auto.js'):
                self._send_file(STATIC/Path(path).name)
            elif path.startswith('/static/fonts/'):
                name=path.rsplit('/',1)[-1]
                if not re.fullmatch(r'[a-z0-9-]+\.woff2',name):return self.send_error(404)
                file=pipeline.root/'assets/fonts'/name
                if not file.is_file():return self.send_error(404)
                self._send_file(file)
            elif path == "/api/local-voice":
                selected_voice = getattr(pipeline, "voice_preference", lambda: normalize_voice(None))()
                self._json({**local_voice.status(), "default_voice": selected_voice})
            elif path.startswith("/local-voice/"):
                file = local_voice.file(path[len("/local-voice/"):])
                if file is None:
                    return self.send_error(404)
                self._send_file(file)
            elif path == "/api/status":
                self._json(pipeline.status())
            elif path == "/api/seylori/status":
                self._json(pipeline.seylori.snapshot())
            elif path.startswith("/api/seylori/music-preview/"):
                from seylori import muzik_oneri
                try:
                    file = muzik_oneri.onizleme(path.rsplit("/", 1)[1])
                except (OSError, ValueError):
                    file = None
                if file is None:
                    return self.send_error(404)
                self._send_file(file)
            elif path.startswith("/seylori-file/"):
                file = _seylori_file(pipeline.draft_dir, path)
                if file is None:
                    return self.send_error(404)
                self._send_file(file)
            elif path == "/api/share/status":
                self._json(sharer.status())
            elif path == "/api/share/payload":
                query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                res = sharer.payload(query.get("token", [""])[0])
                self._json(res, 200 if res.get("ok") else 404)
            elif path == "/api/share/file":
                query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                file = sharer.file_path(query.get("token", [""])[0], query.get("kind", [""])[0])
                if file is None:
                    return self._json({"ok": False, "message": "Dosya bulunamadı."}, 404)
                self._send_file(file)
            elif path == '/api/ideas':
                self._json(pipeline.ideas_status())
            elif path == '/oauth/youtube/callback':
                result=pipeline.studio_action('youtube-callback',urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query),port=self.server.server_address[1])
                self._json({'ok':result.get('ok',False),'message':'YouTube bağlantısı tamamlandı. Kömür paneline dönebilirsin.' if result.get('ok') else result.get('message','Bağlantı tamamlanamadı.')},200 if result.get('ok') else 400)
            elif path.startswith('/backup/'):
                match=re.fullmatch(r'/backup/([a-f0-9]{32})\.zip',path)
                file=project_archive.backup_file(pipeline.root,match[1]) if match else None
                if file is None:return self.send_error(404)
                self._send_file(Path(file))
            elif path.startswith('/studio-file/'):
                match=re.fullmatch(r'/studio-file/([a-f0-9]{32})/([^/]+)',path)
                file=delivery.resolve(pipeline.root,pipeline.out_dir(),match[1],urllib.parse.unquote(match[2])) if match else None
                if file is None:return self.send_error(404)
                self._send_file(file)
            elif path == "/preview.mp3":
                f = pipeline.preview_file()
                if f is None:
                    return self.send_error(404)
                self._send_file(Path(f))
            elif path.startswith(("/video/", "/cover/")):
                self._send_media(path.split("/", 2)[2])
            elif path.startswith('/asset/'):
                file = _media_file(pipeline.root/'assets/support',path.split('/',2)[2])
                if file is None: return self.send_error(404)
                self._send_file(file)
            elif path.startswith('/world-preview/'):
                file = _media_file(STATIC/'worlds',path.split('/',2)[2])
                if file is None: return self.send_error(404)
                self._send_file(file)
            elif path.startswith('/voice-take/'):
                match=re.fullmatch(r'/voice-take/([a-f0-9]{32})\.mp3',path)
                file=pipeline.take_file(match[1]) if match else None
                if file is None:return self.send_error(404)
                self._send_file(file)
            elif path.startswith('/draft-preview/'):
                match=re.fullmatch(r'/draft-preview/([a-f0-9]{32})/(.+)',path)
                if not match:return self.send_error(404)
                page=composition_preview.page_file(pipeline.root,f'/draft-preview/{match[1]}/index.html')
                if page is None:return self.send_error(404)
                file=page if match[2]=='index.html' else composition_preview.asset_file(pipeline.root,match[2])
                if file is None:return self.send_error(404)
                self._send_file(file)
            else:
                self.send_error(404)

        def do_POST(self) -> None:
            if not self._local_host():
                self._drain_rejected_body()
                return self.send_error(403,'Local host required')
            # Başka bir sitenin tarayıcı üzerinden iş başlatmasını engelle:
            # yalnızca JSON (tarayıcı CORS ön kontrolü yapar) ve kendi adresimizden gelen istekler.
            path = urllib.parse.urlsplit(self.path).path
            origin = self.headers.get("Origin")
            port = self.server.server_address[1]
            ext_origin_ok = path == "/api/share/report" and bool(origin and origin.startswith("chrome-extension://"))
            if origin and origin not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}") and not ext_origin_ok:
                return self._reject_json({"ok": False, "message": "İzin verilmeyen kaynak."}, 403)
            if path in ('/api/assets','/api/backup-import'):
                if (self.headers.get('Content-Type') or '').split(';')[0].lower() != 'application/octet-stream':
                    return self._reject_json({'ok': False, 'message': 'Dosya bekleniyor.'},415)
                try:
                    n=int(self.headers.get('Content-Length') or 0)
                    maximum=200 if path=='/api/backup-import' else 50
                    if not 0<n<=maximum*1024*1024: raise ValueError()
                except ValueError:
                    return self._reject_json({'ok':False,'message':'Dosya izin verilen boyutu aşıyor.'},413)
                if path=='/api/backup-import':
                    res=pipeline.stage_backup(self.rfile.read(n))
                    return self._json(res,409 if res.get('message')=='meşgul' else 200 if res.get('ok') else 400)
                name=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('name',[''])[0]
                query=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                metadata={k:query[k][0] for k in ('source','credit','license') if k in query}
                res=pipeline.upload_media(name,self.rfile.read(n),metadata=metadata) if metadata else pipeline.upload_media(name,self.rfile.read(n))
                return self._json(res,409 if res.get('message')=='meşgul' else 200 if res.get('ok') else 400)
            if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
                return self._reject_json({"ok": False, "message": "JSON bekleniyor."}, 415)
            path = urllib.parse.urlsplit(self.path).path
            try:
                data = self._body()
            except (ValueError, UnicodeError):
                return self._json({"ok": False, "message": "Geçerli bir JSON nesnesi gönder."}, 400)
            if path.startswith('/api/studio/'):
                action=path[len('/api/studio/'):]
                res=pipeline.studio_action(action,data,port=self.server.server_address[1])
                return self._json(res,409 if res.get('message')=='meşgul' else 200 if res.get('ok') else 400)
            if path in ('/api/ideas/generate','/api/ideas/favorite','/api/assistant'):
                method={'/api/ideas/generate':pipeline.start_ideas,
                        '/api/ideas/favorite':pipeline.favorite_idea,
                        '/api/assistant':pipeline.start_assistant}[path]
                res=method(data)
                return self._json(res,409 if res.get('message')=='meşgul' else 200 if res.get('ok') else 400)
            if path == '/api/source/fetch':
                try:
                    res = source_fetch.fetch(data.get('url', ''))
                except ValueError as exc:
                    return self._json({'ok': False, 'message': str(exc)}, 400)
                return self._json(res, 200)
            if path == '/api/visuals/retry':
                res = pipeline.retry_visuals()
                return self._json(res, 409 if res.get('message') == 'meşgul' else 200 if res.get('ok') else 400)
            if path == "/api/local-voice":
                result, code = local_voice.generate(data)
                return self._json(result, code)
            if path == "/api/local-voice/preference":
                try:
                    pipeline.set_voice_preference(data.get("voice"))
                except ValueError as exc:
                    return self._json({"ok": False, "message": str(exc)}, 400)
                except OSError:
                    return self._json({"ok": False, "message": "Ses tercihi kaydedilemedi."}, 500)
                return self._json({"ok": True, "voice": data["voice"]})
            if path == '/api/queue/save':
                res = pipeline.queue_save(data)
                return self._json(res, 409 if res.get('message') == 'meşgul' else 200 if res.get('ok') else 400)
            if path == '/api/queue/load':
                res = pipeline.queue_load(str(data.get('id', '')))
                return self._json(res, 409 if res.get('message') == 'meşgul' else 200 if res.get('ok') else 400)
            if path == '/api/queue/delete':
                res = pipeline.queue_delete(str(data.get('id', '')))
                return self._json(res, 409 if res.get('message') == 'meşgul' else 200 if res.get('ok') else 400)
            if path == "/api/auto/start":
                idea = str(data.get("idea", "")).strip()
                if not idea:
                    return self._json({"ok": False, "message": "Fikir boş."}, 400)
                res = pipeline.auto.start(idea, voice=data.get("voice")) if "voice" in data else pipeline.auto.start(idea)
                return self._json(res, 409 if res.get("message") == "meşgul" else 200 if res.get("ok") else 400)
            if path == "/api/seylori/start":
                idea, hareket = data.get("idea", ""), data.get("hareket", False)
                if not isinstance(idea, str) or not isinstance(hareket, bool):
                    return self._json({"ok": False, "message": "Fikir veya hareket seçimi geçersiz."}, 400)
                res = pipeline.seylori.start(idea, hareket, voice=data.get("voice"))
                return self._json(res, 409 if res.get("message") == "meşgul" else 200 if res.get("ok") else 400)
            if path in ("/api/auto/approve-voice", "/api/seylori/approve-voice"):
                flow = pipeline.seylori if path.startswith("/api/seylori/") else pipeline.auto
                res = flow.approve_voice(data.get("voice"))
                return self._json(res, 409 if res.get("message") == "meşgul" else 200 if res.get("ok") else 400)
            if path in ("/api/auto/cancel", "/api/auto/retry", "/api/seylori/cancel", "/api/seylori/retry"):
                flow = pipeline.seylori if path.startswith("/api/seylori/") else pipeline.auto
                res = flow.cancel() if path.endswith("/cancel") else flow.retry()
                return self._json(res, 409 if res.get("message") == "meşgul" else 200 if res.get("ok") else 400)
            if path == "/api/share/start":
                res = sharer.start(str(data.get("platform", "")), str(data.get("slug", "")))
                return self._json(res, 409 if res.get("message") == "meşgul" else 200 if res.get("ok") else 400)
            if path == "/api/share/report":
                res = sharer.report(
                    str(data.get("token", "")),
                    str(data.get("state", "")),
                    str(data.get("message", "")),
                    origin=origin,
                )
                code = 200 if res.get("ok") else 400 if res.get("message") else 404
                return self._json(res, code)
            if path == "/api/share/youtube-text":
                res = sharer.youtube_text(str(data.get("slug", "")))
                return self._json(res, 200 if res.get("ok") else 400)
            if path == "/api/write":
                idea = str(data.get("idea", "")).strip()
                if not idea:
                    return self._json({"ok": False, "message": "Fikir boş."}, 400)
                voice = data.get("voice")
                if voice is not None and (not isinstance(voice, str) or voice not in VOICES):
                    return self._json({"ok": False, "message": "Listeden bir ses seç."}, 400)
                ok = pipeline.start_write(idea) if voice is None else pipeline.start_write(idea, voice=voice)
            elif path == "/api/rewrite":
                ok = pipeline.start_rewrite()
            elif path == "/api/render":
                ok = pipeline.start_render()
            elif path == "/api/preview":
                ok = pipeline.start_preview(data) if data else pipeline.start_preview()
            elif path == "/api/save":
                scenes = data.get("scenes")
                if not isinstance(scenes, dict):
                    return self._json({"ok": False, "message": "Geçersiz senaryo."}, 400)
                res = pipeline.save_draft(scenes,base_revision=data['base_revision']) if 'base_revision' in data else pipeline.save_draft(scenes)
                return self._json(res, 409 if res.get("message") == "meşgul" or res.get('conflict') else 400 if not res.get("ok") and res.get("message") else 200)
            elif path == '/api/visual-preview':
                res=pipeline.visual_preview()
                return self._json(res,409 if res.get('message')=='meşgul' else 200 if res.get('ok') else 400)
            elif path == '/api/restore':
                res=pipeline.restore_draft(data.get('id'))
                return self._json(res,409 if res.get('message')=='meşgul' else 200 if res.get('ok') else 400)
            elif path == '/api/hook':
                index = data.get('index')
                if type(index) is not int:
                    return self._json({'ok': False, 'message': 'Geçerli bir açılış seç.'}, 400)
                res = pipeline.select_hook(index)
                return self._json(res, 409 if res.get('message') == 'meşgul' else 200 if res.get('ok') else 400)
            elif path == '/api/measurements':
                record = data.get('record')
                if not isinstance(record, dict):
                    return self._json({'ok': False, 'message': 'Geçerli bir ölçüm gönder.'}, 400)
                res = pipeline.save_measurement(record)
                return self._json(res, 409 if res.get('message') == 'meşgul' else 200 if res.get('ok') else 400)
            elif path == "/api/open-folder":
                from app import procs

                procs.open_folder(pipeline.out_dir())
                ok = True
            else:
                return self.send_error(404)
            if ok:
                self._json({"ok": True})
            else:
                self._json({"ok": False, "message": "Şu an başka bir iş çalışıyor ya da bu adım için koşullar uygun değil."}, 409)

        def _send_media(self, raw_name: str) -> None:
            file = _media_file(Path(pipeline.out_dir()), raw_name)
            if file is None:
                return self.send_error(404)
            self._send_file(file)

        def _send_file(self, file: Path) -> None:
            size = file.stat().st_size
            start, end = 0, size - 1
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
                else:  # son N bayt
                    start = max(size - int(m.group(2)), 0)
                if start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            else:
                self.send_response(200)
            length = end - start + 1
            self.send_header("Content-Type", MEDIA_TYPES.get(file.suffix.lower()) or mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")  # aynı slug yeniden render edilince eskisi görünmesin
            self.send_header("Content-Length", str(length))
            self.end_headers()
            with file.open("rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(1 << 16, remaining))
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                    except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                        return  # tarayıcı ileri sarınca bağlantıyı keser
                    remaining -= len(chunk)

    srv = QuietServer(("127.0.0.1", port), Handler, has_active_work=has_active_work)
    srv.sharer = sharer
    return srv


def main() -> None:
    from app.pipeline import Pipeline

    root = Path(__file__).resolve().parent.parent
    with make_server(Pipeline(root)) as srv:
        url = f"http://127.0.0.1:{PORT}"
        print(f"Kömür Video çalışıyor: {url}  (kapatmak için bu pencereyi kapat)")
        webbrowser.open(url)
        srv.serve_forever()


if __name__ == "__main__":
    main()
