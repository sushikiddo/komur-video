"""Google Fonts'tan bir ailenin latin ve latin-ext woff2 dosyalarını assets/fonts/'a indirir.

Kullanım: python tools/fetch_fonts.py "Aile Adı" stem [ağırlık]
  örn.  python tools/fetch_fonts.py "JetBrains Mono" jetbrains "400;800"
Dosyalar: assets/fonts/<stem>-latin.woff2 ve <stem>-latin-ext.woff2.
latin-ext yoksa (Türkçe ğ ş İ eksik) hata verir ve hiçbir şey yazmaz.
Değişken fontlarda Google tek dosyada tüm ağırlıkları verir.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys
import urllib.parse
import subprocess

ROOT = Path(__file__).resolve().parent.parent
# woff2 dönmesi için modern bir tarayıcı kimliği gerekir
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


def parse_css(css: str) -> dict[str, str]:
    """'/* latin */' ve '/* latin-ext */' bloklarındaki woff2 adreslerini döndürür."""
    out = {}
    for sub, body in re.findall(r"/\*\s*([\w-]+)\s*\*/\s*@font-face\s*\{(.*?)\}", css, re.S):
        if sub in ("latin", "latin-ext") and sub not in out:
            m = re.search(r"url\((https://[^)]+\.woff2)\)", body)
            if m:
                out[sub] = m.group(1)
    return out


def get(url: str) -> bytes:
    # curl: bu makinede Python'un SSL bağlantısı Google'a "invalid session id" veriyor
    return subprocess.run(["curl", "-sfL", "-m", "30", "--retry", "4", "--retry-all-errors", "-A", UA, url],
                          check=True, capture_output=True).stdout


def main(family: str, stem: str, weight: str = "400") -> int:
    q = urllib.parse.quote(family) + (f":wght@{weight}" if weight != "400" else "")
    css = get(f"https://fonts.googleapis.com/css2?family={q}&display=block").decode("utf-8")
    urls = parse_css(css)
    if "latin-ext" not in urls or "latin" not in urls:
        print(f"HATA: {family} için latin/latin-ext yok: {sorted(urls)}")
        return 1
    dest = ROOT / "assets" / "fonts"
    dest.mkdir(parents=True, exist_ok=True)
    for sub, url in urls.items():
        data = get(url)
        (dest / f"{stem}-{sub}.woff2").write_bytes(data)
        print(f"{stem}-{sub}.woff2  {len(data) // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
