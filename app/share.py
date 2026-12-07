"""TikTok ve Instagram taslak paylaşım otomasyonu (Chrome CDP + Playwright).

KESİN KURAL: Bu modül hiçbir koşulda platformun son paylaşım tuşuna basmaz.
Taslak (video, kapak, açıklama) doldurulur ve durulur; kullanıcı Chrome'da
kontrol edip Paylaş tuşuna kendisi basar.
"""
from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import output_layout

CDP_HOST = "127.0.0.1"
CDP_PORT = 9333
CDP_URL = f"http://{CDP_HOST}:{CDP_PORT}"
CHROME_WAIT_SECONDS = 15.0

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

_WORD_RE = re.compile(r"[^\W\d_]+")
_ANCESTOR_READ_JS = (
    "(el) => {"
    " const p = el && el.closest ? el.closest('button,[role=button],a,[role=menuitem],[role=tab]') : null;"
    " if (!p) return [];"
    " return [p.innerText || '', p.getAttribute('aria-label') || '', p.getAttribute('title') || ''];"
    "}"
)

SECTION_HEADERS = {
    "YOUTUBE SHORTS": "youtube",
    "TIKTOK": "tiktok",
    "INSTAGRAM REELS": "instagram",
}

CHAR_LIMITS = {
    "tiktok": 4000,
    "instagram": 2200,
}

PLATFORM_LABELS = {
    "tiktok": "TikTok",
    "instagram": "Instagram",
}

READY_MESSAGES = {
    "tiktok": "TikTok taslağı hazır: Chrome'da kontrol edip Paylaş'a sen bas.",
    "instagram": "Instagram taslağı hazır: Kömür hesabında olduğunu kontrol edip Paylaş'a sen bas.",
}

_CHROME_LOCK = threading.Lock()


def _click(locator, allow=frozenset()) -> None:
    """Tüm tıklamaların tek kapısı; son paylaşım tuşuna basmayı engeller."""
    allowed = {str(w).casefold() for w in allow}
    labels: list[str] = []
    read_ok = False

    try:
        text = locator.inner_text()
        read_ok = True
        if text:
            labels.append(str(text))
    except Exception:
        pass

    for attr in ("aria-label", "title"):
        try:
            val = locator.get_attribute(attr)
            read_ok = True
            if val:
                labels.append(str(val))
        except Exception:
            pass

    try:
        ancestor_vals = locator.evaluate(_ANCESTOR_READ_JS)
        read_ok = True
        if isinstance(ancestor_vals, (list, tuple)):
            for val in ancestor_vals:
                if val:
                    labels.append(str(val))
    except Exception:
        pass

    if not read_ok:
        raise RuntimeError("Tıklanacak öğenin etiketi okunamadı; güvenlik nedeniyle tıklama engellendi.")

    for raw in labels:
        for word in _WORD_RE.findall(raw.casefold()):
            if word in FORBIDDEN_WORDS and word not in allowed:
                raise RuntimeError(f"Yasaklı paylaşım tuşuna tıklama engellendi: {raw!r}")

    locator.click()


def _type_text(page, text: str) -> None:
    """Açıklamayı yalın Enter olayı üretmeden satır satır yazar."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for idx, line in enumerate(lines):
        if idx > 0:
            page.keyboard.press("Shift+Enter")
        if line:
            page.keyboard.insert_text(line)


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


def _port_open(host: str = CDP_HOST, port: int = CDP_PORT, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _ensure_chrome(profile_dir: Path | None = None) -> None:
    """Paylaşım Chrome profilini 9333 portunda açık tutar; zaten açıksa yeniden başlatmaz."""
    with _CHROME_LOCK:
        if _port_open():
            return
        chrome = _find_chrome()
        if profile_dir is None:
            profile_dir = Path.cwd() / ".studio" / "share-chrome"
        profile_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            str(chrome),
            f"--user-data-dir={profile_dir}",
            f"--remote-debugging-port={CDP_PORT}",
            f"--remote-debugging-address={CDP_HOST}",
            "--no-first-run",
        ]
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
        subprocess.Popen(cmd, **popen_kwargs)
        deadline = time.monotonic() + CHROME_WAIT_SECONDS
        while time.monotonic() < deadline:
            if _port_open():
                return
            time.sleep(0.3)
        raise RuntimeError("Chrome 15 saniye içinde hazır olmadı (port 9333 açılmadı).")


def _sync_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright kurulu değil: pip install playwright") from exc
    return sync_playwright()


def _connect(p):
    # Chrome 158 varsayılan bağlamda Browser.setDownloadBehavior komutunu reddediyor
    # ('Browser context management is not supported'); no_defaults Playwright'ın
    # bu varsayılanları kullanıcının Chrome'una uygulamasını atlar.
    return p.chromium.connect_over_cdp(CDP_URL, no_defaults=True)


def _click_first_text(page, labels: tuple[str, ...], error_msg: str) -> None:
    for label in labels:
        loc = page.get_by_text(label, exact=True)
        if loc.count():
            _click(loc.first)
            return
    raise RuntimeError(error_msg)


def _dismiss_tips(page) -> None:
    """TikTok'un "Anladım" bilgi baloncuklarını kapatır; açıklama kutusunu örtüyorlar."""
    for _ in range(3):
        tip = page.get_by_text("Anladım", exact=True)
        if not tip.count() or not tip.first.is_visible():
            return
        _click(tip.first)
        time.sleep(1)


def _tiktok_flow(page, video: Path, cover: Path, text: str) -> None:
    """TikTok Studio yükleme akışı: video + açıklama + kapak. Paylaş'a basmaz."""
    page.goto("https://www.tiktok.com/tiktokstudio/upload", wait_until="domcontentloaded")
    page.bring_to_front()
    page.set_viewport_size({"width": 1400, "height": 900})

    page.locator('input[type="file"][accept*="video"]').first.set_input_files(str(video))

    editor = page.locator('div[contenteditable="true"]').first
    editor.wait_for(timeout=120_000)
    time.sleep(5)
    _dismiss_tips(page)
    _click(editor)
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    _type_text(page, text)
    page.keyboard.press("Escape")

    # TUZAK: "Değiştir" videoyu değiştirir, "Düzenle" video düzenleyicisini açar; bunlara basma.
    edit_cover = page.get_by_text("Kapağı düzenle", exact=True).first
    edit_cover.wait_for(timeout=120_000)
    time.sleep(5)
    _dismiss_tips(page)
    _click(edit_cover)
    time.sleep(4)

    for label in ("Kapak yükle", "Görsel yükle", "Yükle"):
        tab = page.locator("[role=dialog]").get_by_text(label, exact=True)
        if tab.count():
            _click(tab.first)
            time.sleep(2)
            break

    img = page.locator('input[type="file"][accept*="image"]')
    if not img.count():
        raise RuntimeError("TikTok kapak yükleme alanı bulunamadı.")
    img.first.set_input_files(str(cover))
    time.sleep(5)

    dlg = page.get_by_text("Kapağı düzenleyin", exact=True).locator(
        "xpath=ancestor::*[.//button[normalize-space()='Kaydet']][1]"
    )
    _click(dlg.get_by_role("button", name="Kaydet", exact=True))
    time.sleep(4)


def _instagram_flow(page, video: Path, cover: Path, text: str) -> None:
    """Instagram yükleme akışı: video + orijinal kırpma + kapak + açıklama. Paylaş'a basmaz."""
    page.goto("https://www.instagram.com/", wait_until="domcontentloaded")
    page.bring_to_front()
    page.set_viewport_size({"width": 1400, "height": 900})
    time.sleep(3)

    create_loc = None
    for name in ("Yeni gönderi", "New post", "Oluştur", "Create"):
        loc = page.locator(f'svg[aria-label="{name}" i]')
        if loc.count():
            create_loc = loc.first
            break
    if create_loc is None:
        raise RuntimeError("Instagram yeni gönderi ikonu bulunamadı (oturum açık mı?).")
    _click(create_loc)
    time.sleep(2)

    for name in ("Gönderi", "Post"):
        loc = page.get_by_text(name, exact=True)
        if loc.count():
            _click(loc.first, allow=frozenset({"post"}))
            break
    time.sleep(3)

    dialog = page.locator("[role=dialog]")
    inp = dialog.locator('input[type="file"]')
    try:
        inp.first.wait_for(state="attached", timeout=15_000)
    except Exception:
        raise RuntimeError("Instagram video yükleme alanı bulunamadı.") from None
    inp.first.set_input_files(str(video))
    time.sleep(6)

    ok_btn = page.get_by_text("Tamam", exact=True)
    if ok_btn.count():
        _click(ok_btn.first)
        time.sleep(1)

    crop = page.locator('svg[aria-label="Kırpmayı seç" i], svg[aria-label="Select crop" i]')
    if crop.count():
        _click(crop.first)
        time.sleep(1)
        for orig_label in ("Orijinal", "Original"):
            orig = page.get_by_text(orig_label, exact=True)
            if orig.count():
                _click(orig.first)
                time.sleep(1)
                break

    _click_first_text(dialog, ("İleri", "Next"), "Instagram 'İleri' adımı bulunamadı.")
    time.sleep(4)

    img = dialog.locator('input[type="file"][accept*="image"]')
    if not img.count():
        raise RuntimeError("Instagram kapak yükleme alanı bulunamadı.")
    img.first.set_input_files(str(cover))
    time.sleep(5)

    _click_first_text(dialog, ("İleri", "Next"), "Instagram kapak sonrası 'İleri' adımı bulunamadı.")
    time.sleep(4)

    box = page.locator('[role=dialog] div[contenteditable="true"]').first
    box.wait_for(timeout=30_000)
    _click(box)
    _type_text(page, text)
    time.sleep(2)


class Sharer:
    """TikTok ve Instagram taslak hazırlama işlerini arka planda yönetir."""

    def __init__(self, root: Path, out_dir_fn) -> None:
        self.root = Path(root)
        self.out_dir_fn = out_dir_fn
        self.profile_dir = self.root / ".studio" / "share-chrome"
        self._lock = threading.Lock()
        self._state: dict[str, dict[str, str]] = {
            "tiktok": {"state": "idle", "message": "", "slug": ""},
            "instagram": {"state": "idle", "message": "", "slug": ""},
        }
        self._threads: dict[str, threading.Thread | None] = {
            "tiktok": None,
            "instagram": None,
        }

    def status(self) -> dict[str, dict[str, str]]:
        with self._lock:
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
        if platform not in ("tiktok", "instagram"):
            return {"ok": False, "message": "Geçersiz platform. 'tiktok' veya 'instagram' olmalı."}
        if not _valid_slug(slug):
            return {"ok": False, "message": "Geçersiz video adı (slug)."}

        label = PLATFORM_LABELS[platform]
        out_dir = Path(self.out_dir_fn())
        video = out_dir / f"{slug}.mp4"
        cover = out_dir / f"{slug}-kapak.png"
        desc_file = output_layout.sources(out_dir) / f"{slug}-aciklama.txt"

        if not video.is_file():
            return {"ok": False, "message": f"Video dosyası bulunamadı: {video.name}"}
        if not cover.is_file():
            return {"ok": False, "message": f"Kapak görseli bulunamadı: {cover.name}"}
        if not desc_file.is_file():
            return {"ok": False, "message": f"Açıklama dosyası bulunamadı: {desc_file.name}"}

        sections = parse_description(desc_file.read_text(encoding="utf-8"))
        text = sections.get(platform)
        if not text:
            return {"ok": False, "message": f"Açıklama dosyasında {label} bölümü bulunamadı."}

        limit = CHAR_LIMITS[platform]
        if len(text) > limit:
            return {
                "ok": False,
                "message": f"{label} açıklaması {limit} karakter sınırını aşıyor ({len(text)} karakter).",
            }

        with self._lock:
            if self._state[platform]["state"] == "working":
                return {"ok": False, "message": "meşgul"}
            self._state[platform] = {
                "state": "working",
                "message": f"{label} hazırlanıyor…",
                "slug": slug,
            }
            thread = threading.Thread(
                target=self._run,
                args=(platform, slug, video, cover, text),
                daemon=True,
            )
            self._threads[platform] = thread
            thread.start()
        return {"ok": True}

    def _run(self, platform: str, slug: str, video: Path, cover: Path, text: str) -> None:
        try:
            _ensure_chrome(self.profile_dir)
            with _sync_playwright() as p:
                browser = _connect(p)
                context = browser.contexts[0] if browser.contexts else browser.new_context()
                page = context.new_page()
                flow = _tiktok_flow if platform == "tiktok" else _instagram_flow
                flow(page, video, cover, text)
        except Exception as exc:
            err = (str(exc).strip() or type(exc).__name__)[:200]
            if "has been closed" in err:
                err = ("Kömür Chrome penceresi iş sürerken kapandı. "
                       "Pencereyi açık bırakıp tuşa yeniden bas.")
            with self._lock:
                self._state[platform] = {"state": "error", "message": err, "slug": slug}
            return
        with self._lock:
            self._state[platform] = {
                "state": "ready",
                "message": READY_MESSAGES[platform],
                "slug": slug,
            }
