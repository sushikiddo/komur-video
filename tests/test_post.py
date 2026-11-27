"""Render sonrası açıklama dosyası: platform başına başlık + açıklama + o platformun etiketleri."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import build  # noqa: E402

POST = {
    "title": "Ajanlara iş devret",
    "description": "Büyük işi böl, sen kontrol et.",
    "tags": {"youtube": ["#Shorts", "ClaudeCode"], "tiktok": ["#keşfet"], "instagram": ["#ai", "#reels"]},
}


def test_post_text_has_one_block_per_platform_with_its_own_tags():
    text = build.post_text(POST)
    yt, tt, ig = text.split("\n\n\n")
    assert yt.startswith("YOUTUBE SHORTS\n") and "#Shorts #ClaudeCode" in yt  # eksik # eklenir
    assert tt.startswith("TIKTOK\n") and "#keşfet" in tt and "#Shorts" not in tt
    assert ig.startswith("INSTAGRAM REELS\n") and "#ai #reels" in ig
    for block in (yt, tt, ig):
        assert "Ajanlara iş devret" in block and "Büyük işi böl, sen kontrol et." in block


def test_write_post_creates_aciklama_file(tmp_path):
    build.write_post({"slug": "08-x", "post": POST}, tmp_path)
    assert (tmp_path / "08-x-aciklama.txt").read_text(encoding="utf-8") == build.post_text(POST)


def test_write_post_skips_when_no_post(tmp_path):
    build.write_post({"slug": "08-x"}, tmp_path)
    assert not any(tmp_path.iterdir())
