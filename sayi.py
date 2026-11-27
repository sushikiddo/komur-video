"""Ekranda rakam, seste yazı: metindeki sayıları Türkçe okunuşlarına çevirir.

"Opus 5.6'da" -> "Opus beş nokta altıda", "%30" -> "yüzde otuz", "1.000" -> "bin".
Sıra sayıları ("1.") çevrilmez; senaryoda yazıyla yazılır (Birincisi, İkincisi).
"""
import re

ONES = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
SCALES = [(10**12, "trilyon"), (10**9, "milyar"), (10**6, "milyon"), (1000, "bin")]

# binlik ayraçlı sayı (1.000, 12.500.000) ya da ondalıklı/düz sayı; ardından gelen kesme işareti ekle birleşir
NUMBER = re.compile(r"(%)?(?:(\d{1,3}(?:\.\d{3})+)(?![.,]?\d)|(\d+)(?:([.,])(\d+))?)('(?=\w))?")


def _under_1000(n):
    hundreds, rest = divmod(n, 100)
    parts = []
    if hundreds:
        parts.append("yüz" if hundreds == 1 else f"{ONES[hundreds]} yüz")
    tens, ones = divmod(rest, 10)
    parts += [w for w in (TENS[tens], ONES[ones]) if w]
    return " ".join(parts)


def number_words(n):
    """Tam sayının Türkçe okunuşu: 2026 -> 'iki bin yirmi altı'."""
    if n == 0:
        return "sıfır"
    parts = []
    for scale, name in SCALES:
        q, n = divmod(n, scale)
        if q:
            parts.append(name if scale == 1000 and q == 1 else f"{number_words(q)} {name}")
    if n:
        parts.append(_under_1000(n))
    return " ".join(parts)


def _fraction(digits):
    zeros = len(digits) - len(digits.lstrip("0"))
    rest = digits.lstrip("0")
    return " ".join(["sıfır"] * zeros + ([number_words(int(rest))] if rest else []))


def spoken(text):
    """Metindeki her sayıyı okunuşuyla değiştirir; sonuçta rakam kalmaz."""
    def repl(m):
        pct, thousands, whole, sep, frac, _apos = m.groups()
        if thousands:
            words = number_words(int(thousands.replace(".", "")))
        else:
            words = number_words(int(whole))
            if sep:
                words += (" nokta " if sep == "." else " virgül ") + _fraction(frac)
        if pct:
            words = "yüzde " + words
        before = text[m.start() - 1] if m.start() else ""
        after = text[m.end()] if m.end() < len(text) else ""
        if before.isalpha():
            words = " " + words
        if after.isalpha() and not _apos:
            words += " "
        return words

    return NUMBER.sub(repl, text)
