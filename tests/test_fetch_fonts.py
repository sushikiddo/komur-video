from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fetch_fonts  # noqa: E402

SAMPLE = """/* cyrillic */
@font-face {
  font-family: 'X';
  src: url(https://fonts.gstatic.com/s/x/cyr.woff2) format('woff2');
}
/* latin-ext */
@font-face {
  font-family: 'X';
  src: url(https://fonts.gstatic.com/s/x/ext.woff2) format('woff2');
}
/* latin */
@font-face {
  font-family: 'X';
  src: url(https://fonts.gstatic.com/s/x/lat.woff2) format('woff2');
}
"""


def test_parse_css_picks_latin_and_ext():
    assert fetch_fonts.parse_css(SAMPLE) == {
        "latin": "https://fonts.gstatic.com/s/x/lat.woff2",
        "latin-ext": "https://fonts.gstatic.com/s/x/ext.woff2",
    }


def test_parse_css_without_ext():
    only = SAMPLE.split("/* latin-ext */")[0] + "/* latin */" + SAMPLE.split("/* latin */")[1]
    assert "latin-ext" not in fetch_fonts.parse_css(only)
