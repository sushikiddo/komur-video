"""Faz 1 tests: SSRF-safe source_fetch, general Reels storytelling, and expressive Kömür rig."""
import copy
import io
import json
import re
import urllib.error
import xml.etree.ElementTree as ET

import pytest

from app import ideas
import blocking
import build
import direction
import source_fetch
import storytelling


class _FakeResponse:
    def __init__(self, url, body, content_type="text/html; charset=utf-8"):
        self._url = url
        self._body = body if isinstance(body, bytes) else body.encode("utf-8")
        self.headers = {"Content-Type": content_type}

    def geturl(self):
        return self._url

    def read(self, n=-1):
        return self._body if n < 0 else self._body[:n]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _FakeOpener:
    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def open(self, req, timeout=12):
        url = req.full_url
        self.calls.append(url)
        if url not in self.routes:
            raise urllib.error.URLError("not found")
        body, ctype = self.routes[url]
        return _FakeResponse(url, body, ctype)


@pytest.mark.parametrize("bad", [
    "",
    "http://tr.wikipedia.org/wiki/Tunguska",
    "https://127.0.0.1/secret",
    "https://localhost/secret",
    "https://192.168.1.10/admin",
    "https://user:pass@example.com/a",
    "https://example.com:8443/a",
    "https://[::1]/x",
    "https://example.local/x",
    "javascript:alert(1)",
    "file:///C:/Windows/win.ini",
])
def test_source_fetch_rejects_unsafe_urls(bad):
    with pytest.raises(ValueError):
        source_fetch.validate_public_https(bad, resolve_dns=False)


def test_source_fetch_rejects_dns_resolving_to_private_ip(monkeypatch):
    monkeypatch.setattr(
        source_fetch.socket,
        "getaddrinfo",
        lambda host, port, type=None: [(2, 1, 6, "", ("127.0.0.1", 443))],
    )
    with pytest.raises(ValueError, match="Yerel veya özel ağ"):
        source_fetch.validate_public_https("https://example.com/article", resolve_dns=True)


def test_source_fetch_extracts_wikipedia_summary_and_html():
    wiki_url = "https://tr.wikipedia.org/wiki/Tunguska_Olay%C4%B1"
    api_url = "https://tr.wikipedia.org/api/rest_v1/page/summary/Tunguska_Olay%C4%B1"
    summary_text = (
        "Tunguska Olayı, 30 Haziran 1908 sabahı Sibirya'da Podkamennaya Tunguska Nehri "
        "yakınlarında gerçekleşen devasa hava patlamasıdır. Yaklaşık 80 milyon ağacı "
        "devirmesine rağmen yerde bir çarpma krateri bırakmamıştır. Bilim insanları "
        "patlamanın bir göktaşının yerden kilometrelerce yukarıda parçalanmasıyla oluştuğunu "
        "değerlendirmektedir."
    )
    opener = _FakeOpener({
        api_url: (json.dumps({"title": "Tunguska Olayı", "extract": summary_text}), "application/json"),
    })
    res = source_fetch.fetch(wiki_url, resolve_dns=False, opener=opener)
    assert res["ok"] is True
    assert res["title"] == "Tunguska Olayı"
    assert "80 milyon" in res["excerpt"]
    assert "[DOĞRULANMIŞ KAYNAK ÖZETİ]" in res["brief"]
    assert api_url in opener.calls


def test_source_fetch_extracts_clean_article_html_without_scripts():
    url = "https://example.org/aircraft-window-hole"
    html_doc = """
    <html><head><title>Uçak Penceresindeki Minik Delik</title>
    <script>alert("secret");</script><style>body{color:red}</style></head>
    <body><nav>Menü Linkleri burada uzunca yer kaplıyor ama atlanmalı.</nav>
    <p>Uçak pencereleri aslında üç ayrı akrilik katmandan oluşur ve ortadaki katmanda küçük bir basınç deliği bulunur.</p>
    <p>Bu küçük delik kabin basıncının doğrudan dış cam tarafından taşınmasını sağlar ve buğulanmayı önler.[1]</p>
    <footer>Telif hakkı ve alt bilgi satırı atlanmalıdır.</footer></body></html>
    """
    opener = _FakeOpener({url: (html_doc, "text/html; charset=utf-8")})
    res = source_fetch.fetch(url, resolve_dns=False, opener=opener)
    assert res["title"] == "Uçak Penceresindeki Minik Delik"
    assert "üç ayrı akrilik katmandan" in res["excerpt"]
    assert "alert(" not in res["excerpt"]
    assert "Menü Linkleri" not in res["excerpt"]
    assert "[1]" not in res["excerpt"]


def test_general_reels_series_and_idea_categories_are_backwards_compatible():
    assert {"deniyor", "dogru-sanilan", "bir-soru", "nerede-hata",
            "perde-arkasi", "tek-karar", "gorunmeyen-ayrinti"} <= set(storytelling.SERIES)
    assert {"all", "ai", "science", "history", "daily",
            "mystery", "psychology", "engineering", "nature"} <= set(ideas.CATEGORIES)
    assert {"any", "curious", "calm", "energetic", "twist", "documentary"} <= set(ideas.STYLES)


def test_komur_svg_contains_expressive_mimic_layers_and_valid_xml():
    root = ET.fromstring(build.KOMUR_SVG)
    ns = {"svg": "http://www.w3.org/2000/svg"}
    for ident in (
        "tail", "ear-left", "ear-right", "pupil-l", "pupil-r",
        "expr-lid-l", "expr-lid-r", "cheek-l", "cheek-r",
        "brow-left", "brow-right", "mouth-neutral", "mouth-smile",
        "mouth-serious", "mouth-smirk", "whiskers-l", "whiskers-r",
    ):
        assert root.find(f".//*[@id='{ident}']", ns) is not None, ident


@pytest.mark.parametrize("tone", ["merakli", "saskin", "ciddi", "alayci", "heyecanli", "gulerek", "gizemli", "sakin"])
def test_expression_animation_is_finite_distinct_and_non_overlapping(tone):
    sc = dict(
        id="e1", start=4.0, speech=3.5, dur=4.2, visual="none",
        blocking="goster", tone=tone,
        support=dict(kind="animation", presentation="scene", at_word=2, reveal_word=4),
        wt=[("Bir", 4.0, 4.4), ("garip", 4.6, 5.0), ("ayrıntı", 5.2, 5.8), ("var", 6.0, 6.6)],
    )
    before = copy.deepcopy(sc)
    js = blocking.animation(sc, 0, first=True)
    assert sc == before
    assert "#brow-left" in js and "#tail" in js and "#ear-left" in js
    assert "#mouth-smile" in js and "#pupil-l" in js
    assert not any(tok in js for tok in ("repeat:", "yoyo", "Math.random", "onComplete"))
    # All tweens stay within [start, start + dur] and never overlap on same (selector, prop)
    lanes = {}
    for line in js.splitlines():
        at = float(re.search(r", ([\d.]+)\);$", line).group(1))
        assert 4.0 <= at <= 8.20011
        dm = re.search(r"duration: ([\d.]+)", line)
        if not dm or float(dm.group(1)) == 0:
            continue
        stop = at + float(dm.group(1))
        assert stop <= 8.20011
        sel = re.search(r'tl\.to\("([^"]+)"', line).group(1)
        for prop in re.findall(r"\b(x|y|rotation|scaleX|scaleY|opacity):", line):
            lane = lanes.setdefault((sel, prop), [])
            assert all(stop <= a + .00011 or at >= b - .00011 for a, b in lane), (sel, prop, line)
            lane.append((at, stop))
