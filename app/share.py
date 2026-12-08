"""TikTok, Instagram ve YouTube taslak paylaşım eşgüdümü (Chrome eklentisi + yerel sunucu).

KESİN KURAL: Bu modül ve Kömür Chrome eklentisi hiçbir koşulda platformun son
paylaşım/yayınlama/kaydetme tuşuna basmaz. Taslak (video, kapak, açıklama) normal
Chrome'da yeni sekmede doldurulur ve durulur; kullanıcı kontrol edip son tuşa kendisi basar.
"""
from __future__ import annotations

import os
import re
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

import output_layout

TOKEN_TTL = 15 * 60.0
EXTENSION_TIMEOUT = 45.0
STALE_AFTER_SEEN = 120.0
MAX_REPORT_MESSAGE = 300

FORBIDDEN_WORDS = frozenset({
    "paylaş",
    "paylas",
    "gönder",
    "gonder",
    "yayınla",
    "yayinla",
    "post",
    "share",
    "publish",
    "paylaşın",
    "gönderin",
})

SECTION_HEADERS = {
    "YOUTUBE SHORTS": "youtube",
    "TIKTOK": "tiktok",
    "INSTAGRAM REELS": "instagram",
}

YOUTUBE_TITLE_LIMIT = 100

CHAR_LIMITS = {
    "tiktok": 4000,
    "instagram": 2200,
    "youtube": 5000,
}

PLATFORM_LABELS = {
    "tiktok": "TikTok",
    "instagram": "Instagram",
    "youtube": "YouTube",
}

READY_MESSAGES = {
    "tiktok": "TikTok taslağı hazır: Chrome'da kontrol edip Paylaş'a sen bas.",
    "instagram": "Instagram taslağı hazır: Kömür hesabında olduğunu kontrol edip Paylaş'a sen bas.",
    "youtube": "YouTube taslağı hazır: Kömür kanalında olduğunu kontrol et, görünürlüğü seçip Kaydet'e sen bas.",
}

UPLOAD_URLS = {
    "tiktok": "https://www.tiktok.com/tiktokstudio/upload",
    "instagram": "https://www.instagram.com/",
    "youtube": "https://studio.youtube.com/",
}

EXTENSION_TIMEOUT_MESSAGE = (
    "Eklenti yanıt vermedi. Chrome'da Kömür eklentisi kurulu ve açık mı? "
    "(Kurulum: chrome://extensions → Geliştirici modu → Paketlenmemiş öğe yükle → "
    "tools/komur-chrome-extension)"
)
STALE_AFTER_SEEN_MESSAGE = "Eklentiden 2 dakikadır haber yok."

_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]+")


def _clean_message(message: object) -> str:
    return _CTRL_RE.sub(" ", str(message or "")).strip()[:MAX_REPORT_MESSAGE]


def parse_description(text: str) -> dict[str, str]:
    """Açıklama dosyasını YOUTUBE SHORTS / TIKTOK / INSTAGRAM REELS bölümlerine ayırır."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        key = SECTION_HEADERS.get(line.strip())
        if key is not None:
            current = key
            sections.setdefault(current, [])
        elif current is not None:
            sections[current].append(line)
    result: dict[str, str] = {}
    for key, lines in sections.items():
        body = "\n".join(lines).strip()
        if body:
            result[key] = body
    return result


def split_youtube_section(text: str) -> tuple[str, str]:
    """YouTube bölümünü (başlık, açıklama) olarak ayırır.

    İlk boş olmayan satır başlık, kalan satırlar (baştaki boş satırlar kırpılmış)
    açıklama olur.
    """
    lines = text.splitlines()
    title = ""
    rest_start = len(lines)
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped:
            title = stripped
            rest_start = i + 1
            break
    rest = lines[rest_start:]
    while rest and not rest[0].strip():
        rest.pop(0)
    description = "\n".join(rest).rstrip()
    return title, description


def _valid_slug(slug: str) -> bool:
    if not isinstance(slug, str):
        return False
    s = slug.strip()
    if not s or s != slug:
        return False
    if any(tok in s for tok in ("/", "\\", "..", ":")):
        return False
    return Path(s).name == s


def _find_chrome() -> Path:
    candidates: list[Path] = []
    if sys.platform == "win32":
        for env_key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(env_key)
            if base:
                candidates.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
    elif sys.platform == "darwin":
        candidates.append(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
    else:
        for p in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
            candidates.append(Path(p))
    for path in candidates:
        if path.is_file():
            return path
    raise RuntimeError("Google Chrome bulunamadı. Lütfen Google Chrome'un kurulu olduğundan emin ol.")


def _open_in_chrome(url: str) -> None:
    """Verilen adresi kullanıcının normal Google Chrome penceresinde yeni sekmede açar."""
    if sys.platform == "darwin":
        subprocess.run(["open", "-a", "Google Chrome", url], check=True, timeout=15)
        return
    chrome = _find_chrome()
    popen_kwargs: dict = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if sys.platform == "win32":
        popen_kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )
    else:
        popen_kwargs["start_new_session"] = True
    subprocess.Popen([str(chrome), url], **popen_kwargs)


class Sharer:
    """TikTok, Instagram ve YouTube taslak paylaşım oturumlarını ve eklenti durumunu yönetir."""

    def __init__(self, root: Path, out_dir_fn, *, clock=time.monotonic) -> None:
        self.root = Path(root)
        self.out_dir_fn = out_dir_fn
        self._clock = clock
        self._lock = threading.Lock()
        self._state: dict[str, dict[str, str]] = {
            "tiktok": {"state": "idle", "message": "", "slug": ""},
            "instagram": {"state": "idle", "message": "", "slug": ""},
            "youtube": {"state": "idle", "message": "", "slug": ""},
        }
        self._tokens: dict[str, dict] = {}

    def _sweep_locked(self, now: float) -> None:
        for tok, entry in list(self._tokens.items()):
            platform = entry["platform"]
            last_seen = entry["last_seen"]
            created = entry["created"]
            if last_seen is None and (now - created) >= EXTENSION_TIMEOUT:
                self._tokens.pop(tok, None)
                if self._state[platform]["state"] == "working":
                    self._state[platform] = {
                        "state": "error",
                        "message": EXTENSION_TIMEOUT_MESSAGE,
                        "slug": entry["slug"],
                    }
            elif last_seen is not None and (now - last_seen) >= STALE_AFTER_SEEN:
                self._tokens.pop(tok, None)
                if self._state[platform]["state"] == "working":
                    self._state[platform] = {
                        "state": "error",
                        "message": STALE_AFTER_SEEN_MESSAGE,
                        "slug": entry["slug"],
                    }
            elif (now - created) >= TOKEN_TTL:
                self._tokens.pop(tok, None)
                if self._state[platform]["state"] == "working":
                    self._state[platform] = {
                        "state": "error",
                        "message": "Paylaşım oturumunun süresi doldu.",
                        "slug": entry["slug"],
                    }

    def status(self) -> dict[str, dict[str, str]]:
        with self._lock:
            self._sweep_locked(self._clock())
            return {k: dict(v) for k, v in self._state.items()}

    def _desc_file(self, slug: str) -> Path:
        out_dir = Path(self.out_dir_fn())
        return output_layout.sources(out_dir) / f"{slug}-aciklama.txt"

    def youtube_text(self, slug: str) -> dict:
        if not _valid_slug(slug):
            return {"ok": False, "message": "Geçersiz video adı (slug)."}
        desc_file = self._desc_file(slug)
        if not desc_file.is_file():
            return {"ok": False, "message": f"Açıklama dosyası bulunamadı: {desc_file.name}"}
        sections = parse_description(desc_file.read_text(encoding="utf-8"))
        text = sections.get("youtube")
        if not text:
            return {"ok": False, "message": "Açıklama dosyasında YouTube bölümü bulunamadı."}
        return {"ok": True, "text": text}

    def start(self, platform: str, slug: str) -> dict:
        if platform not in ("tiktok", "instagram", "youtube"):
            return {"ok": False, "message": "Geçersiz platform. 'tiktok', 'instagram' veya 'youtube' olmalı."}
        if not _valid_slug(slug):
            return {"ok": False, "message": "Geçersiz video adı (slug)."}

        label = PLATFORM_LABELS[platform]
        out_dir = Path(self.out_dir_fn()).resolve()
        video = (out_dir / f"{slug}.mp4").resolve()
        cover = (out_dir / f"{slug}-kapak.png").resolve()
        desc_file = output_layout.sources(out_dir) / f"{slug}-aciklama.txt"

        if video.parent != out_dir or not video.is_file():
            return {"ok": False, "message": f"Video dosyası bulunamadı: {slug}.mp4"}
        if cover.parent != out_dir or not cover.is_file():
            return {"ok": False, "message": f"Kapak görseli bulunamadı: {slug}-kapak.png"}
        if not desc_file.is_file():
            return {"ok": False, "message": f"Açıklama dosyası bulunamadı: {desc_file.name}"}

        sections = parse_description(desc_file.read_text(encoding="utf-8"))
        text = sections.get(platform)
        if not text:
            return {"ok": False, "message": f"Açıklama dosyasında {label} bölümü bulunamadı."}

        title: str | None = None
        if platform == "youtube":
            title, text = split_youtube_section(text)
            if not title:
                return {"ok": False, "message": "Açıklama dosyasında YouTube başlığı bulunamadı."}
            if "<" in title or ">" in title:
                return {"ok": False, "message": "YouTube başlığı '<' veya '>' karakteri içeremez."}
            if len(title) > YOUTUBE_TITLE_LIMIT:
                return {
                    "ok": False,
                    "message": f"{label} başlığı {YOUTUBE_TITLE_LIMIT} karakter sınırını aşıyor ({len(title)} karakter).",
                }

        limit = CHAR_LIMITS[platform]
        if len(text) > limit:
            return {
                "ok": False,
                "message": f"{label} açıklaması {limit} karakter sınırını aşıyor ({len(text)} karakter).",
            }

        token = secrets.token_urlsafe(32)
        now = self._clock()
        entry = {
            "platform": platform,
            "slug": slug,
            "video": video,
            "cover": cover,
            "text": text,
            "created": now,
            "last_seen": None,
            "origin": None,
        }
        if title is not None:
            entry["title"] = title

        with self._lock:
            self._sweep_locked(now)
            if self._state[platform]["state"] == "working":
                active = [e for e in self._tokens.values() if e["platform"] == platform]
                if active:
                    last_activity = max(
                        e["last_seen"] if e["last_seen"] is not None else e["created"]
                        for e in active
                    )
                    if (now - last_activity) < STALE_AFTER_SEEN:
                        return {"ok": False, "message": "meşgul"}
            for old_tok, old_entry in list(self._tokens.items()):
                if old_entry["platform"] == platform:
                    self._tokens.pop(old_tok, None)
            self._tokens[token] = entry
            self._state[platform] = {
                "state": "working",
                "message": "Chrome'da sekme açılıyor…",
                "slug": slug,
            }

        url = f"{UPLOAD_URLS[platform]}#komur={token}"
        try:
            _open_in_chrome(url)
        except Exception as exc:
            if isinstance(exc, subprocess.TimeoutExpired):
                err = "Chrome sekmesi 15 saniye içinde açılamadı."
            elif isinstance(exc, RuntimeError):
                err = _clean_message(exc) or "Chrome'da sekme açılamadı."
            else:
                detail = _clean_message(exc)
                err = _clean_message(f"Chrome'da sekme açılamadı: {detail}") if detail else "Chrome'da sekme açılamadı."
            with self._lock:
                if self._tokens.get(token) is entry:
                    self._tokens.pop(token, None)
                    self._state[platform] = {"state": "error", "message": err, "slug": slug}
            return {"ok": False, "message": err}

        return {"ok": True}

    def payload(self, token: str) -> dict:
        if not isinstance(token, str) or not token:
            return {"ok": False}
        with self._lock:
            now = self._clock()
            self._sweep_locked(now)
            entry = self._tokens.get(token)
            if entry is None:
                return {"ok": False}
            entry["last_seen"] = now
            platform = entry["platform"]
            res = {
                "ok": True,
                "platform": platform,
                "slug": entry["slug"],
                "text": entry["text"],
                "label": PLATFORM_LABELS[platform],
            }
            if platform == "youtube":
                res["title"] = entry["title"]
            return res

    def file_path(self, token: str, kind: str) -> Path | None:
        if kind not in ("video", "cover") or not isinstance(token, str) or not token:
            return None
        with self._lock:
            now = self._clock()
            self._sweep_locked(now)
            entry = self._tokens.get(token)
            if entry is None:
                return None
            entry["last_seen"] = now
            path: Path = entry[kind]
            return path if path.is_file() else None

    def report(
        self,
        token: str,
        state: str,
        message: str = "",
        origin: str | None = None,
    ) -> dict:
        if not isinstance(token, str) or not token:
            return {"ok": False}
        norm_origin = origin.strip() if isinstance(origin, str) else ""
        if not norm_origin.startswith("chrome-extension://"):
            return {"ok": False}
        with self._lock:
            now = self._clock()
            self._sweep_locked(now)
            entry = self._tokens.get(token)
            if entry is None:
                return {"ok": False}
            if entry["origin"] is not None and norm_origin != entry["origin"]:
                return {"ok": False}
            if state not in ("working", "done", "error"):
                return {"ok": False, "message": "Geçersiz durum."}
            if entry["origin"] is None:
                entry["origin"] = norm_origin
            platform = entry["platform"]
            slug = entry["slug"]
            clean = _clean_message(message)
            if state == "working":
                entry["last_seen"] = now
                self._state[platform] = {
                    "state": "working",
                    "message": clean or f"{PLATFORM_LABELS[platform]} hazırlanıyor…",
                    "slug": slug,
                }
            elif state == "done":
                self._tokens.pop(token, None)
                # auto.js yeşil durum için "ready" bekler; eklenti "done" bildirir.
                self._state[platform] = {
                    "state": "ready",
                    "message": clean or READY_MESSAGES[platform],
                    "slug": slug,
                }
            else:
                self._tokens.pop(token, None)
                self._state[platform] = {
                    "state": "error",
                    "message": clean or f"{PLATFORM_LABELS[platform]} hazırlanamadı.",
                    "slug": slug,
                }
            return {"ok": True}
