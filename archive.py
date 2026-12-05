"""Wikimedia Commons'tan serbest lisanslı gerçek arşiv fotoğrafları arar ve içe aktarır."""
from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import media_store
import production

API = 'https://commons.wikimedia.org/w/api.php'
USER_AGENT = 'KomurVideo/1.0 (personal educational video tool; python-urllib)'
TIMEOUT = 20
MIN_SIDE = 700
MAX_RESULTS = 5
WIDTH = 1600
NONE_TTL = 7 * 24 * 3600

ALLOWED_LICENSES = ('public domain', 'pd', 'cc0', 'cc by')
_FORBIDDEN_LICENSE_RE = re.compile(r'\b(sa|nc|nd)\b')
_TAG_RE = re.compile(r'<[^>]+>')
_STOPWORDS = frozenset({
    'the', 'and', 'for', 'with', 'from', 'that', 'this', 'into', 'over', 'under',
    'near', 'about', 'after', 'before', 'between', 'during', 'through', 'without',
    'are', 'was', 'were', 'been', 'being', 'have', 'has', 'had', 'not', 'but',
    'out', 'off', 'all', 'one', 'two', 'its', 'his', 'her', 'their', 'our', 'your',
    'photo', 'photograph', 'image', 'picture', 'file', 'jpg', 'jpeg', 'png',
})


def allowed_license(short_name: str) -> bool:
    if not isinstance(short_name, str):
        return False
    norm = re.sub(r'[\s\-_]+', ' ', short_name.lower()).strip()
    if not norm or _FORBIDDEN_LICENSE_RE.search(norm):
        return False
    return any(norm == prefix or norm.startswith(prefix + ' ') for prefix in ALLOWED_LICENSES)


def _fetch_bytes(url: str, fetch=None) -> bytes:
    if fetch is not None:
        return fetch(url)
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read()


def _get(params: dict, fetch=None) -> dict:
    url = API + '?' + urllib.parse.urlencode(params)
    raw = _fetch_bytes(url, fetch=fetch)
    data = json.loads(raw.decode('utf-8'))
    return data if isinstance(data, dict) else {}


def _clean_text(raw: str, limit: int = 200) -> str:
    text = html.unescape(_TAG_RE.sub(' ', raw or ''))
    return re.sub(r'\s+', ' ', text).strip()[:limit]


def _clean_artist(raw: str) -> str:
    return _clean_text(raw, 200)


def _tokens(text: str) -> list[str]:
    if not text:
        return []
    spaced = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
    spaced = re.sub(
        r'([A-Za-z])(\d)|(\d)([A-Za-z])',
        lambda m: (m.group(1) or m.group(3)) + ' ' + (m.group(2) or m.group(4)),
        spaced,
    )
    return re.findall(r'[^\W_]+', spaced.lower())


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith('es') and word[-3] in ('s', 'x', 'z', 'h'):
        return word[:-2]
    if len(word) > 3 and word.endswith('s') and not word.endswith('ss'):
        return word[:-1]
    return word


def _query_terms(query: str) -> list[str]:
    terms = []
    for tok in _tokens(query or ''):
        if len(tok) < 3 or tok in _STOPWORDS:
            continue
        stem = _stem(tok)
        if stem not in _STOPWORDS and stem not in terms:
            terms.append(stem)
    return terms


def _matches_query(text: str, query: str) -> bool:
    terms = _query_terms(query)
    if len(terms) < 2:
        return False
    target = {_stem(tok) for tok in _tokens(text or '')}
    hits = sum(1 for term in terms if term in target)
    needed = max(2, (len(terms) + 1) // 2)
    return hits >= needed


def search(query: str, fetch=None) -> list[dict]:
    data = _get({
        'action': 'query',
        'generator': 'search',
        'gsrsearch': f'{query} filetype:bitmap',
        'gsrnamespace': 6,
        'gsrlimit': MAX_RESULTS,
        'prop': 'imageinfo',
        'iiprop': 'url|size|extmetadata|mime',
        'iiurlwidth': WIDTH,
        'format': 'json',
    }, fetch=fetch)
    pages = (data.get('query') or {}).get('pages') or {}
    items = pages.values() if isinstance(pages, dict) else pages
    results = []
    for page in sorted((p for p in items if isinstance(p, dict)), key=lambda p: p.get('index', 999999)):
        infos = page.get('imageinfo')
        if not isinstance(infos, list) or not infos or not isinstance(infos[0], dict):
            continue
        info = infos[0]
        meta = info.get('extmetadata') if isinstance(info.get('extmetadata'), dict) else {}
        def _meta(key: str) -> str:
            entry = meta.get(key)
            return str(entry.get('value') or '') if isinstance(entry, dict) else ''
        title = str(page.get('title') or '')
        page_url = str(info.get('descriptionurl') or '')
        if not page_url and title:
            page_url = 'https://commons.wikimedia.org/wiki/' + urllib.parse.quote(title.replace(' ', '_'))
        results.append({
            'title': title,
            'description': _clean_text(_meta('ImageDescription') or _meta('ObjectName'), 500),
            'page': page_url,
            'url': str(info.get('thumburl') or info.get('url') or ''),
            'width': info.get('width') or 0,
            'height': info.get('height') or 0,
            'mime': str(info.get('mime') or ''),
            'license': _meta('LicenseShortName').strip(),
            'artist': _clean_artist(_meta('Artist')),
            'license_url': _meta('LicenseUrl').strip(),
        })
    return results


def pick(results: list[dict], query: str) -> dict | None:
    if len(_query_terms(query)) < 2:
        return None
    for item in results:
        if not isinstance(item, dict):
            continue
        if item.get('mime') not in ('image/jpeg', 'image/png'):
            continue
        width = item.get('width') or 0
        height = item.get('height') or 0
        if not isinstance(width, (int, float)) or not isinstance(height, (int, float)):
            continue
        if min(width, height) < MIN_SIDE:
            continue
        if not allowed_license(item.get('license', '')):
            continue
        haystack = f"{item.get('title') or ''} {item.get('description') or ''}"
        if not _matches_query(haystack, query):
            continue
        if not item.get('url'):
            continue
        return item
    return None


def _cached_matches(saved: dict, query: str) -> bool:
    if not allowed_license(str(saved.get('license') or '')):
        return False
    text = f"{saved.get('title') or ''} {saved.get('description') or ''}".strip()
    if not text:
        source = urllib.parse.unquote(str(saved.get('source') or ''))
        text = source.split('/wiki/', 1)[-1] if '/wiki/' in source else source
    return _matches_query(text, query)


def fetch_image(root, query: str, fetch=None) -> dict | None:
    q = (query or '').strip()
    if not q:
        return None
    try:
        root_path = Path(root).resolve()
        cache_dir = root_path / '.build' / 'archive'
        cache_file = cache_dir / f'{hashlib.sha256(q.encode("utf-8")).hexdigest()}.json'
        if cache_file.is_file() and not cache_file.is_symlink():
            try:
                saved = json.loads(cache_file.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                saved = None
            if isinstance(saved, dict):
                if saved.get('none'):
                    at = saved.get('at', 0)
                    if isinstance(at, (int, float)) and time.time() - at < NONE_TTL:
                        return None
                elif isinstance(saved.get('src'), str) and saved['src'] and _cached_matches(saved, q):
                    return {k: str(saved.get(k) or '') for k in ('src', 'source', 'credit', 'license')}
        results = search(q, fetch=fetch)
        chosen = pick(results, q)
        if chosen is None:
            cache_dir.mkdir(parents=True, exist_ok=True)
            production.atomic_json(cache_file, {'none': True, 'at': time.time()})
            return None
        data = _fetch_bytes(chosen['url'], fetch=fetch)
        ext = '.png' if chosen['mime'] == 'image/png' else '.jpg'
        stem = Path(re.sub(r'^File:', '', chosen['title'], flags=re.I)).stem
        name = (re.sub(r'[^\w -]', '', stem[:80]).strip() or 'archive') + ext
        source = (chosen.get('page') or 'Wikimedia Commons')[:500]
        credit = (chosen.get('artist') or 'Wikimedia Commons')[:500]
        lic = (chosen.get('license') or 'Public domain')[:500]
        src = media_store.import_media(root_path, name, data, metadata={
            'source': source,
            'credit': credit,
            'license': lic,
        })
        result = {'src': src, 'source': source, 'credit': credit, 'license': lic}
        cache_entry = {**result, 'title': chosen.get('title') or '', 'description': chosen.get('description') or ''}
        cache_dir.mkdir(parents=True, exist_ok=True)
        production.atomic_json(cache_file, cache_entry)
        return result
    except (OSError, urllib.error.URLError, ValueError, KeyError, TypeError):
        return None
