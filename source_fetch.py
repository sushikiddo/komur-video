"""SSRF-safe public HTTPS source fetcher for grounded Kömür video scripts.

Fetches plain-text excerpts from public HTTPS articles (with dedicated clean
handling for Wikipedia URLs) so Gemini writes from verified facts rather than
ungrounded memory. Never writes to disk, never follows redirects to private
addresses, and never touches local files or credentials.
"""
from __future__ import annotations

from datetime import datetime
from html.parser import HTMLParser
import ipaddress
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

MAX_BYTES = 1_000_000
MAX_REDIRECTS = 3
MAX_EXCERPT = 2400
TIMEOUT = 12
USER_AGENT = "KomurVideoStudio/1.0 (+https://github.com/sushikiddo/komur-video)"


def validate_public_https(raw_url: str, *, resolve_dns: bool = True) -> tuple[str, str]:
    """Validate that raw_url is a public HTTPS URL with no private/local target."""
    if not isinstance(raw_url, str) or not raw_url.strip() or len(raw_url) > 1000:
        raise ValueError("Geçerli bir HTTPS kaynak adresi gir (en fazla 1000 karakter).")
    url = raw_url.strip()
    if any(ord(c) < 32 or c.isspace() for c in url) or "\\" in url or re.search(r"%0[ad]", url, re.I):
        raise ValueError("Kaynak adresinde geçersiz karakter var.")
    parsed = urllib.parse.urlsplit(url)
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Kaynak adresinin bağlantı noktası geçersiz.") from exc
    host = (parsed.hostname or "").lower()
    if (parsed.scheme != "https" or not host or parsed.username is not None
            or parsed.password is not None or (port is not None and port != 443)
            or host == "localhost" or host.endswith((".localhost", ".local", ".internal"))):
        raise ValueError("Yalnız herkese açık HTTPS (443) bağlantıları okunabilir.")
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        addr = None
    if addr is not None:
        if not addr.is_global:
            raise ValueError("Yerel veya özel ağ adresi okunamaz.")
    else:
        if "%" in host or "." not in host or re.fullmatch(r"(?:[0-9]+|0x[0-9a-f]+)", host.rsplit(".", 1)[-1]):
            raise ValueError("Geçersiz alan adı.")
    if resolve_dns:
        try:
            infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise ValueError("Kaynak adresi çözümlenemedi; bağlantıyı kontrol et.") from exc
        if not infos:
            raise ValueError("Kaynak adresi için IP bulunamadı.")
        for info in infos:
            ip_str = info[4][0].split("%", 1)[0]
            ip = ipaddress.ip_address(ip_str)
            if not ip.is_global:
                raise ValueError("Yerel veya özel ağa çözümlenen adres okunamaz.")
    return url, host


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, resolve_dns: bool = True):
        super().__init__()
        self._resolve_dns = resolve_dns
        self._hops = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self._hops += 1
        if self._hops > MAX_REDIRECTS:
            raise ValueError("Kaynak çok fazla yönlendirme içeriyor.")
        target = urllib.parse.urljoin(req.full_url, newurl)
        validate_public_https(target, resolve_dns=self._resolve_dns)
        return super().redirect_request(req, fp, code, msg, headers, target)


class _ArticleParser(HTMLParser):
    SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "header", "aside", "form"}

    def __init__(self):
        super().__init__()
        self.skip_depth = 0
        self.in_title = False
        self.in_p = False
        self.title_parts: list[str] = []
        self.meta_desc = ""
        self.paragraphs: list[str] = []
        self._cur: list[str] = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if t == "title":
            self.in_title = True
        elif t == "meta":
            mapping = {k.lower(): (v or "") for k, v in attrs}
            if mapping.get("name", "").lower() == "description" or mapping.get("property", "").lower() == "og:description":
                if not self.meta_desc and mapping.get("content", "").strip():
                    self.meta_desc = mapping["content"].strip()
        elif t in ("p", "li", "h1", "h2", "h3"):
            self.in_p = True
            self._cur = []

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if self.skip_depth:
            return
        if t == "title":
            self.in_title = False
        elif t in ("p", "li", "h1", "h2", "h3") and self.in_p:
            self.in_p = False
            text = re.sub(r"\s+", " ", "".join(self._cur)).strip()
            text = re.sub(r"\[\d+\]", "", text).strip()
            if len(text) >= 35:
                self.paragraphs.append(text)
            self._cur = []

    def handle_data(self, data):
        if self.skip_depth:
            return
        if self.in_title:
            self.title_parts.append(data)
        elif self.in_p:
            self._cur.append(data)


def extract_html(raw_html: str, *, limit: int = MAX_EXCERPT) -> tuple[str, str]:
    parser = _ArticleParser()
    parser.feed(raw_html)
    title = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip()[:200]
    parts: list[str] = []
    if parser.meta_desc and (not parser.paragraphs or parser.meta_desc[:40].lower() not in parser.paragraphs[0].lower()):
        parts.append(parser.meta_desc)
    seen: set[str] = set()
    for p in parser.paragraphs:
        key = p[:60].lower()
        if key in seen:
            continue
        seen.add(key)
        parts.append(p)
        if sum(len(x) + 2 for x in parts) >= limit:
            break
    excerpt = "\n\n".join(parts).strip()
    if len(excerpt) > limit:
        excerpt = excerpt[:limit].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
    return title, excerpt


def _wikipedia_api_url(parsed: urllib.parse.SplitResult) -> str | None:
    host = (parsed.hostname or "").lower()
    if not host.endswith(".wikipedia.org"):
        return None
    m = re.match(r"^/wiki/([^/#?]+)$", parsed.path)
    if not m:
        return None
    slug = m.group(1)
    if ":" in urllib.parse.unquote(slug):
        return None
    return f"https://{host}/api/rest_v1/page/summary/{slug}"


def _read_url(url: str, *, resolve_dns: bool = True, timeout: int = TIMEOUT, opener=None) -> tuple[str, str, bytes]:
    validate_public_https(url, resolve_dns=resolve_dns)
    if opener is None:
        opener = urllib.request.build_opener(_SafeRedirect(resolve_dns=resolve_dns))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/json,text/plain;q=0.9"})
    try:
        with opener.open(req, timeout=timeout) as resp:
            final_url = resp.geturl()
            validate_public_https(final_url, resolve_dns=resolve_dns)
            ctype = (resp.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            if ctype and ctype not in ("text/html", "text/plain", "application/json", "application/xhtml+xml"):
                raise ValueError(f"Desteklenmeyen içerik türü: {ctype}")
            data = resp.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                data = data[:MAX_BYTES]
            return final_url, ctype, data
    except ValueError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ValueError("Kaynak sayfası açılamadı veya zaman aşımına uğradı.") from exc


def fetch(raw_url: str, *, resolve_dns: bool = True, opener=None) -> dict:
    """Fetch and summarize a public HTTPS page into a grounded source brief."""
    url, host = validate_public_https(raw_url, resolve_dns=resolve_dns)
    parsed = urllib.parse.urlsplit(url)
    wiki_api = _wikipedia_api_url(parsed)
    title = ""
    excerpt = ""
    final_url = url

    if wiki_api:
        try:
            _, ctype, payload = _read_url(wiki_api, resolve_dns=resolve_dns, opener=opener)
            if "json" in ctype or payload.lstrip().startswith(b"{"):
                info = json.loads(payload.decode("utf-8", errors="replace"))
                title = str(info.get("title") or "").strip()[:200]
                excerpt = str(info.get("extract") or "").strip()[:MAX_EXCERPT]
        except (ValueError, KeyError, TypeError):
            pass

    if len(excerpt) < 280:
        final_url, ctype, payload = _read_url(url, resolve_dns=resolve_dns, opener=opener)
        text = payload.decode("utf-8", errors="replace")
        if ctype == "text/plain":
            body = re.sub(r"\s+", " ", text).strip()[:MAX_EXCERPT]
            if not excerpt:
                excerpt = body
        else:
            html_title, html_excerpt = extract_html(text)
            if not title:
                title = html_title
            if html_excerpt and len(html_excerpt) > len(excerpt):
                excerpt = html_excerpt

    if not excerpt:
        raise ValueError("Sayfadan okunabilir metin çıkarılamadı.")

    final_host = (urllib.parse.urlsplit(final_url).hostname or host).lower()
    fetched_at = datetime.now().astimezone().strftime("%Y-%m-%d")
    title = title or final_host
    brief = format_brief(title=title, url=final_url, excerpt=excerpt, fetched_at=fetched_at)
    return {
        "ok": True,
        "url": final_url,
        "host": final_host,
        "title": title,
        "excerpt": excerpt,
        "fetched_at": fetched_at,
        "char_count": len(excerpt),
        "brief": brief,
    }


def format_brief(*, title: str, url: str, excerpt: str, fetched_at: str) -> str:
    return (
        f"[DOĞRULANMIŞ KAYNAK ÖZETİ]\n"
        f"Başlık: {title}\n"
        f"Kaynak: {url} (çekilme: {fetched_at})\n"
        f"Metin özeti:\n{excerpt}\n"
        f"Not: Tarih, rakam ve somut olay ayrıntılarını bu kaynak özetine dayandır; kaynakta olmayan alıntı veya olay ekleme."
    )
