"""Explicit, read-only YouTube connection and measured Analytics imports.

Only begin_auth launches the external browser. No connector or third-party SDK
is needed at runtime. Credentials never appear in status or provider errors.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import secrets
import tempfile
import time
import unicodedata
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
import webbrowser

import engagement

SCOPES = ("https://www.googleapis.com/auth/yt-analytics.readonly",
          "https://www.googleapis.com/auth/youtube.readonly")
DEFAULT_REDIRECT = "http://127.0.0.1:8765/oauth/youtube/callback"
AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
REPORT_ENDPOINT = "https://youtubeanalytics.googleapis.com/v2/reports"
_MAX_BYTES = 2_000_000
_VIDEO = re.compile(r"[A-Za-z0-9_-]{11}\Z")


def _safe_path(root, *parts):
    root = Path(root).resolve()
    target = root.joinpath(*parts)
    current = root
    for part in parts:
        current = current / part
        if current.is_symlink() or (hasattr(current, "is_junction") and current.is_junction()):
            raise ValueError("Bağlantı veya ölçüm deposu bağlantılı bir yol olamaz.")
    if not target.resolve().is_relative_to(root):
        raise ValueError("Depo yolu proje dışına çıkamaz.")
    return target


def _store(root):
    return _safe_path(root, ".studio", "connections", "credentials-youtube.json")


def _load(path):
    if not path.exists():
        return {}
    try:
        if path.stat().st_size > _MAX_BYTES:
            raise ValueError
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError
        return data
    except (OSError, ValueError, UnicodeError, RecursionError):
        raise ValueError("YouTube özel deposu okunamadı; mevcut dosya korundu.") from None


def _write(path, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".youtube-", suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            os.chmod(temporary, 0o600)
            json.dump(data, stream, ensure_ascii=False, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except OSError:
        raise ValueError("YouTube özel deposu kaydedilemedi.") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


@contextmanager
def _locked(root):
    path = _store(root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        lock = _safe_path(root, ".studio", "connections", "credentials-youtube.json.lock")
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError("YouTube bağlantısı kilitli; işlem bitince yeniden deneyin.") from None
    except OSError:
        raise ValueError("YouTube özel deposuna erişilemiyor.") from None
    try:
        os.close(descriptor)
        yield path, _load(path)
    finally:
        lock.unlink(missing_ok=True)


def _secret(value, limit=8192):
    return (isinstance(value, str) and 0 < len(value) <= limit
            and value == value.strip() and not any(ord(c) < 32 or ord(c) == 127 for c in value))


def _expiry(value):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 < value <= 10**9:
        raise ValueError("Google geçerli bir belirteç süresi döndürmedi.")
    return time.time() + value


def _tokens(response, previous=None):
    if not isinstance(response, dict) or not _secret(response.get("access_token")):
        raise ValueError("Google geçerli bir erişim belirteci döndürmedi.")
    if not isinstance(response.get("token_type", "Bearer"), str) or response.get("token_type", "Bearer").lower() != "bearer":
        raise ValueError("Google belirteç türü desteklenmiyor.")
    if "scope" in response and (not isinstance(response["scope"], str)
                                or not set(SCOPES).issubset(response["scope"].split())):
        raise ValueError("YouTube salt okunur izinleri tamamlanmadı; yeniden bağlanın.")
    token = dict(previous or {})
    token.update(access_token=response["access_token"], expires_at=_expiry(response.get("expires_in")))
    if "refresh_token" in response:
        if not _secret(response["refresh_token"]):
            raise ValueError("Google yenileme belirteci geçersiz.")
        token["refresh_token"] = response["refresh_token"]
        token.pop("refresh_expires_at", None)
    if "refresh_token_expires_in" in response:
        token["refresh_expires_at"] = _expiry(response["refresh_token_expires_in"])
    return token


def status(root):
    """Read-only public state, never refreshes tokens or opens a browser."""
    try:
        data = _load(_store(root))
        configured = bool(data.get("client"))
        token = data.get("token") or {}
        valid_access = _secret(token.get("access_token")) and token.get("expires_at", 0) > time.time() + 30
        can_refresh = _secret(token.get("refresh_token")) and token.get("refresh_expires_at", float("inf")) > time.time() + 30
        connected = bool(configured and (valid_access or can_refresh))
        state = ("not_configured" if not configured else "connected" if connected
                 else "expired" if token else "disconnected")
        result = {"configured": configured, "connected": connected, "state": state,
                  "scope": list(SCOPES), "message": "Salt okunur bağlantı hazır." if connected else "Gerçek YouTube verisi için hesabı bağlayın veya CSV içe alın."}
        if isinstance(data.get("last_sync"), dict):
            # Whitelist public metadata rather than returning arbitrary disk content.
            last = data["last_sync"]
            if all(isinstance(last.get(k), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", last[k]) for k in ("start", "end")):
                result["last_sync"] = {"start": last["start"], "end": last["end"]}
        return result
    except (ValueError, OSError, TypeError, AttributeError):
        return {"configured": False, "connected": False, "state": "disconnected",
                "scope": list(SCOPES), "message": "YouTube bağlantı deposu doğrulanamadı."}


def configure(root, client):
    if not isinstance(client, dict) or "web" in client:
        raise ValueError("Google Desktop app OAuth istemci JSON nesnesini girin.")
    client = client.get("installed", client)
    if (not isinstance(client, dict) or not _secret(client.get("client_id"), 300)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+\.apps\.googleusercontent\.com", client["client_id"])
            or ("client_secret" in client and not _secret(client["client_secret"], 300))):
        raise ValueError("Google Desktop app OAuth istemci bilgisi geçersiz.")
    clean = {k: client[k] for k in ("client_id", "client_secret") if k in client}
    with _locked(root) as (path, data):
        # A changed client must never reuse the previous account's tokens.
        if data.get("client") != clean:
            data = {"client": clean}
        _write(path, data)
    return {"ok": True, **status(root)}


def _redirect(uri):
    try:
        parsed = urlsplit(uri)
        if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1"
                or parsed.username is not None or parsed.password is not None
                or parsed.path != "/oauth/youtube/callback" or parsed.query or parsed.fragment
                or parsed.port is None or not 1 <= parsed.port <= 65535):
            raise ValueError
        return uri
    except (ValueError, TypeError, AttributeError):
        raise ValueError("OAuth dönüş adresi 127.0.0.1 üzerinde geçerli bir callback olmalı.") from None


def begin_auth(root, redirect_uri=DEFAULT_REDIRECT):
    redirect_uri = _redirect(redirect_uri)
    with _locked(root) as (path, data):
        if not data.get("client"):
            raise ValueError("Önce Google Desktop app istemcisini yapılandırın.")
        verifier, state = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
        data["pending"] = {"verifier": verifier, "state": state, "redirect_uri": redirect_uri, "expires_at": time.time() + 600}
        _write(path, data)
        url = AUTH_ENDPOINT + "?" + urlencode({"client_id": data["client"]["client_id"], "redirect_uri": redirect_uri,
                "response_type": "code", "scope": " ".join(SCOPES), "state": state, "code_challenge": challenge,
                "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent"})
    try:
        opened = bool(webbrowser.open(url))
    except Exception:
        opened = False
    return {"ok": True, "auth_url": url, "expires_in": 600, "browser_opened": opened}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Google isteği beklenmeyen bir yönlendirme döndürdü.")


def _request_json(url, data=None, token=None):
    """Fixed HTTPS hosts, bounded read/time, no redirects or provider error bodies."""
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in ("oauth2.googleapis.com", "youtubeanalytics.googleapis.com"):
        raise ValueError("Google istek adresi geçersiz.")
    headers = {"Accept": "application/json"}
    payload = None
    if data is not None:
        payload = urlencode(data).encode("ascii")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    try:
        request = Request(url, data=payload, headers=headers)
        with build_opener(_NoRedirect()).open(request, timeout=20) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ValueError
        result = json.loads(raw)
        if not isinstance(result, dict) or "error" in result:
            raise ValueError
        return result
    except Exception:
        raise ValueError("Google isteği tamamlanamadı; izinleri, bağlantıyı ve tarihleri kontrol edin. Gerekirse hesabı yeniden bağlayın.") from None


def complete_auth(root, query, redirect_uri=DEFAULT_REDIRECT):
    redirect_uri = _redirect(redirect_uri)
    if isinstance(query, str):
        if len(query) > 20000:
            raise ValueError("OAuth callback geçersiz.")
        query = parse_qs(query.lstrip("?"), keep_blank_values=True, max_num_fields=20)
    if not isinstance(query, dict):
        raise ValueError("OAuth callback geçersiz.")
    clean = {}
    for key in ("state", "code", "error"):
        value = query.get(key)
        if isinstance(value, list):
            if len(value) != 1:
                raise ValueError("OAuth callback yinelenen alan içeriyor.")
            value = value[0]
        if value is not None and not _secret(value):
            raise ValueError("OAuth callback alanı geçersiz.")
        clean[key] = value
    with _locked(root) as (path, data):
        pending = data.get("pending") or {}
        if (not clean.get("state") or not isinstance(pending.get("state"), str)
                or not secrets.compare_digest(clean["state"], pending["state"])
                or pending.get("redirect_uri") != redirect_uri):
            raise ValueError("OAuth state veya dönüş adresi doğrulanamadı; yeniden bağlanın.")
        # Consume before network: callback replay/racing processes cannot exchange twice.
        data.pop("pending", None)
        _write(path, data)
        if pending.get("expires_at", 0) <= time.time():
            raise ValueError("OAuth oturum süresi doldu; yeniden bağlanın.")
        if clean.get("error") or not clean.get("code"):
            raise ValueError("Google oturum izni tamamlanmadı; yeniden bağlanın.")
        response = _request_json(TOKEN_ENDPOINT, data={**data["client"], "code": clean["code"],
            "code_verifier": pending["verifier"], "redirect_uri": redirect_uri, "grant_type": "authorization_code"})
        data["token"] = _tokens(response)
        _write(path, data)
    return {"ok": True, **status(root)}


def _inputs(mapping, start, end):
    try:
        if (not isinstance(start, str) or not isinstance(end, str)
                or date.fromisoformat(start).isoformat() != start
                or date.fromisoformat(end).isoformat() != end or start > end):
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError("Ölçüm dönemi için YYYY-MM-DD başlangıç/bitiş tarihleri girin.") from None
    if not isinstance(mapping, dict) or not 1 <= len(mapping) <= 500:
        raise ValueError("1–500 video kimliği ve yerel bölüm eşlemesi girin.")
    for video, slug in mapping.items():
        if (not isinstance(video, str) or not _VIDEO.fullmatch(video)
                or not isinstance(slug, str) or not engagement._KEY.fullmatch(slug)):
            raise ValueError("Video kimliği veya yerel bölüm eşlemesi geçersiz; dosya yolu kullanmayın.")


def _number(value, turkish=False):
    if type(value) is bool or value is None:
        raise ValueError("Ölçüm sayısı geçersiz.")
    text = str(value).strip()
    # Locale is selected by the CSV header, never guessed per number.
    pattern = r"(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d+)?" if turkish else r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?"
    if not re.fullmatch(pattern, text, flags=re.ASCII):
        raise ValueError("Ölçüm sayısının ondalık/binlik ayırıcı biçimi geçersiz.")
    text = text.replace(".", "").replace(",", ".") if turkish else text.replace(",", "")
    try:
        number = Decimal(text)
        if not number.is_finite() or number < 0 or number > 10**15:
            raise ValueError
        return number
    except (InvalidOperation, ValueError):
        raise ValueError("Ölçüm sayısı sonlu ve negatif olmayan bir değer olmalı.") from None


def _row(video, values, mapping, start, end, source):
    if not isinstance(video, str) or not _VIDEO.fullmatch(video) or video not in mapping:
        raise ValueError("CSV/API videosunun yerel bölüm eşlemesi yok.")
    views = values.get("views")
    if type(views) is not int or not 0 <= views <= 10**12:
        raise ValueError("Görüntüleme sayısı geçerli bir tam sayı olmalı.")
    row = {"slug": mapping[video], "platform": "youtube", "test_id": f"youtube-{start}-{end}",
           "variant": video, "source": source, "youtube_video_id": video,
           "period_start": start, "period_end": end, **values}
    errors = engagement.validate_record(row)
    if errors:
        raise ValueError(" ".join(errors))
    return row


def _save(root, batch, start, end, source):
    result = engagement.save_import_batch(_safe_path(root, ".engagement", "metrics.json"), batch)
    return {"ok": True, **result, "period": {"start": start, "end": end}, "source": source,
            "message": "Gerçek ölçümler kaydedildi; API son günleri gecikmeli döndürebilir. Eksik videolar sıfır sayılmadı." if batch else "Bu dönem için ölçüm satırı bulunamadı; sıfır ölçüm oluşturulmadı."}


def _header(value):
    return " ".join(unicodedata.normalize("NFKC", value).replace("İ", "I").casefold().replace("ı", "i").strip().split())


_HEADERS = {
    "content": "video", "video": "video", "video id": "video", "içerik": "video", "video kimliği": "video", "video kimligi": "video",
    "views": "views", "görüntüleme": "views", "görüntülemeler": "views", "görüntüleme sayısı": "views",
    "average view duration": "avg_watch_seconds", "ortalama görüntüleme süresi": "avg_watch_seconds",
    "watch time (hours)": "watch_hours", "izlenme süresi (saat)": "watch_hours",
    "watch time (minutes)": "watch_minutes", "estimatedminuteswatched": "watch_minutes",
    "averageviewduration": "avg_watch_seconds", "izlenme süresi (dakika)": "watch_minutes",
}
_HEADERS = {_header(k): v for k, v in _HEADERS.items()}


def import_csv(root, text, mapping, start, end):
    _inputs(mapping, start, end)
    if not isinstance(text, str) or len(text.encode("utf-8")) > _MAX_BYTES or "\x00" in text:
        raise ValueError("CSV UTF-8 metni en fazla 2 MB olmalı.")
    try:
        first = text.lstrip("\ufeff").splitlines()[0]
        delimiter = ";" if first.count(";") > first.count(",") else ","
        reader = csv.reader(io.StringIO(text.lstrip("\ufeff")), delimiter=delimiter, strict=True)
        raw_headers = next(reader)
        headers = [_HEADERS.get(_header(h)) for h in raw_headers]
        known = [h for h in headers if h]
        if "video" not in known or "views" not in known or len(known) != len(set(known)) or ("watch_hours" in known and "watch_minutes" in known):
            raise ValueError("CSV benzersiz video ve görüntüleme başlıkları içermeli.")
        turkish = any(_header(h) in (_header("Görüntüleme"), _header("Görüntülemeler"), _header("Görüntüleme sayısı")) for h in raw_headers)
        batch = []
        for cells in reader:
            if not cells or all(not c.strip() for c in cells):
                continue
            if len(cells) != len(headers) or len(batch) >= 10000:
                raise ValueError("CSV satır boyutu veya kayıt sayısı geçersiz.")
            fields = {key: value.strip() for key, value in zip(headers, cells) if key}
            video = fields.pop("video")
            # Studio adds one aggregate row. It is never imported as a video.
            if video.casefold() in ("total", "totals", "toplam"):
                continue
            count = _number(fields.get("views"), turkish)
            if count != count.to_integral_value():
                raise ValueError("Görüntüleme sayısı tam sayı olmalı.")
            values = {"views": int(count)}
            for key in ("avg_watch_seconds", "watch_hours", "watch_minutes"):
                value = fields.get(key)
                if not value:
                    continue
                if key == "avg_watch_seconds" and ":" in value:
                    parts = value.split(":")
                    if not 2 <= len(parts) <= 3 or any(not re.fullmatch(r"\d+", p) for p in parts) or any(int(p) >= 60 for p in parts[1:]):
                        raise ValueError("Ortalama izleme süresi mm:ss veya hh:mm:ss olmalı.")
                    number = sum(int(p) * 60**i for i, p in enumerate(reversed(parts)))
                else:
                    number = float(_number(value, turkish))
                values["watch_minutes" if key == "watch_hours" else key] = number * 60 if key == "watch_hours" else number
            batch.append(_row(video, values, mapping, start, end, "youtube_csv"))
    except (csv.Error, StopIteration, IndexError):
        raise ValueError("CSV biçimi okunamadı; YouTube Studio tablo dışa aktarımını kullanın.") from None
    return _save(root, batch, start, end, "youtube_csv")


def sync(root, start, end, mapping):
    _inputs(mapping, start, end)
    with _locked(root) as (path, data):
        token = data.get("token") or {}
        if not data.get("client") or not _secret(token.get("access_token")):
            raise ValueError("Gerçek YouTube hesabı bağlı değil; önce oturum açın.")
        if token.get("expires_at", 0) <= time.time() + 30:
            if not _secret(token.get("refresh_token")) or token.get("refresh_expires_at", float("inf")) <= time.time() + 30:
                raise ValueError("YouTube bağlantı süresi doldu; yeniden oturum açın.")
            response = _request_json(TOKEN_ENDPOINT, data={**data["client"], "refresh_token": token["refresh_token"], "grant_type": "refresh_token"})
            token = data["token"] = _tokens(response, token)
            _write(path, data)
        batch = []
        for page in range(3):
            params = {"ids": "channel==MINE", "startDate": start, "endDate": end,
                      "dimensions": "video", "metrics": "views,averageViewDuration,estimatedMinutesWatched",
                      "filters": "video==" + ",".join(sorted(mapping)), "maxResults": 200, "startIndex": page * 200 + 1,
                      "sort": "video"}
            response = _request_json(REPORT_ENDPOINT + "?" + urlencode(params), token=token["access_token"])
            headers = response.get("columnHeaders")
            if not isinstance(headers, list) or any(not isinstance(h, dict) for h in headers):
                raise ValueError("YouTube rapor başlıkları geçersiz; hiçbir ölçüm kaydedilmedi.")
            names = [h.get("name") for h in headers]
            expected = ("video", "views", "averageViewDuration", "estimatedMinutesWatched")
            if len(names) != 4 or any(not isinstance(n, str) for n in names) or set(names) != set(expected):
                raise ValueError("YouTube rapor ölçümleri beklenen şemayla eşleşmiyor.")
            api_rows = response.get("rows", [])
            if not isinstance(api_rows, list) or len(api_rows) > 200:
                raise ValueError("YouTube rapor satırları geçersiz.")
            for cells in api_rows:
                if not isinstance(cells, list) or len(cells) != len(names):
                    raise ValueError("YouTube rapor satırı geçersiz.")
                fields = dict(zip(names, cells))
                values = {"views": fields["views"]}
                for remote, local in (("averageViewDuration", "avg_watch_seconds"), ("estimatedMinutesWatched", "watch_minutes")):
                    if fields[remote] is not None:
                        values[local] = fields[remote]
                batch.append(_row(fields["video"], values, mapping, start, end, "youtube_api"))
            if len(api_rows) < 200:
                break
        result = _save(root, batch, start, end, "youtube_api")
        data["last_sync"] = {"start": start, "end": end}
        _write(path, data)
    return result
