"""Seylori biçiminde dikey video kurgusu (PIL + ffmpeg).

Girdi klasörü: hikaye.json, ses.mp3 + ses.json (kelime zamanları), gorsel/NN.png (ya da NN.mp4 hareketli plan),
isteğe bağlı muzik.mp3 + muzik.json. Çıktı: video.mp4, kapak.png, aciklama.txt.

Ölçüler Seylori'nin 32 videosundan çıkarıldı (docs/seylori-uretim-rehberi.md):
plan ~2,4 sn, sert kesme; üstte koyu italik serif başlık (0–3 sn, sonda döngüde yeniden); 1–3 kelimelik
karaoke altyazı (okunan kelime sarı) ya da krem ışık hâlesinde serif cümle parçası; müzik konuşmanın
~9 dB altında, ses bitince ~2 sn sürer.
Kullanım: python3 -m seylori.render <hikaye klasörü> [--taslak]   (--taslak: 540x960, hızlı deneme)
"""
from __future__ import annotations

import itertools
import json
import math
import random
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

FONTS = Path(__file__).resolve().parent / 'fonts'
FPS = 30
TAIL = 2.2              # ses bittikten sonra müzikle kalan süre
TITLE_END = 2.4         # başlığın ekranda kaldığı süre (Seylori: 1,6–2,2 sn)
LOOP_SHOT = 1.2         # döngü planı (ilk planın tekrarı) videonun son anı, başlıkla birlikte; başlık okunsun diye Seylori'nin 0,45–0,9 sn'sinden biraz uzun
SATURATION = 0.86       # üretilen çizimler Seylori'den turuncu; hafif soldurma
FIRST_SHOT = 2.0        # ilk plan başlık yazılırken değişmez (Seylori'de açılış planı başlıkla birlikte kalır)
YELLOW = (248, 188, 60)  # Seylori karelerinden ölçüldü
WHITE = (255, 252, 244)
INK = (44, 32, 24)       # başlık mürekkebi
GLOW = (255, 247, 228)   # başlığın arkasındaki krem hâle
TITLE_PX = 84            # başlık yazı boyu (1080 genişlikte); Seylori'de büyük harf yüksekliği bizimkinin ~1,2 katıydı
STROKE = (56, 36, 22)


def tr_upper(s: str) -> str:
    return s.replace('i', 'İ').replace('ı', 'I').upper()


def _font(name: str, size: int, weight: int | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / name), size)
    if weight is not None:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


# ---------------------------------------------------------------- zamanlama
def sentence_starts(words: list[dict]) -> list[int]:
    starts, new = [], True
    for i, w in enumerate(words):
        if new:
            starts.append(i)
        new = w['w'].rstrip('"”’').endswith(('.', '?', '!', '…'))
    return starts


def line_starts(metin: str, words: list[dict]) -> list[int] | None:
    """Planlardaki 'cumle' metnin SATIRIDIR (alıntı satırında iki cümle olabilir): her satırın ilk kelimesinin sırası.

    Kelimeler seslendirilen metnin boşluklarla bölünmüş hâlidir; satır başına aynı dönüşümle sayılır.
    Sayım tutmazsa None döner ve noktalamaya göre cümleler kullanılır."""
    from seylori.ses import spoken
    counts = [len(spoken(line).split()) for line in metin.splitlines() if line.strip()]
    if sum(counts) != len(words):
        return None
    starts, n = [], 0
    for c in counts:
        starts.append(n)
        n += c
    return starts


def display_words(metin: str, words: list[dict]) -> list[str] | None:
    """Altyazıda görünecek kelimeler metnin özgün yazımıyla gelir: 'üç' değil '3'.

    Metindeki bir kelime seste birden çok kelimeye dönüşürse ('2100' → 'iki bin yüz') özgün yazım ilkine
    konur, ötekiler boş kalır. Sayım tutmazsa None döner ve altyazı seslendirilen kelimeleri gösterir."""
    from seylori.ses import spoken
    out: list[str] = []
    for token in metin.split():
        n = len(spoken(token).split())
        if n:
            out += [re.sub(r'[“”"]', '', token)] + [''] * (n - 1)
    return out if len(out) == len(words) else None


def _line_splits(words: list[dict], a: int, b: int, n: int) -> list[int]:
    """Bir satırı n plana bölerken her parçanın ilk kelimesi.

    Satırda yeterince virgül/nokta varsa kesmeler noktalamaya oturur: orantılı konumlara en yakın, her parçada en az
    iki kelime bırakan noktalama birleşimi seçilir. Yoksa satır kelime sayısıyla orantılı bölünür."""
    if n <= 1:
        return [a]
    marks = [j for j in range(a + 1, b) if words[j - 1]['w'].rstrip('"”’').endswith((',', ';', ':', '.', '?', '!', '…'))]
    targets = [a + (b - a) * k / n for k in range(1, n)]
    fits = [c for c in itertools.combinations(marks, n - 1)
            if all(y - x >= 2 for x, y in zip((a, *c), (*c, b)))]
    if fits:
        best = min(fits, key=lambda c: sum(abs(x - t) for x, t in zip(c, targets)))
        return [a, *best]
    return [a + (b - a) * k // n for k in range(n)]


def shot_times(plans: list[dict], words: list[dict], total: float, starts: list[int] | None = None) -> list[float]:
    """Her planın başlangıç zamanı: planın satırının ilk kelimesi; aynı satıra düşen sonraki planlar satırı böler.

    İlk plan başlık ekrandayken en az FIRST_SHOT saniye kalır; kesmeler arası en az 0,6 sn."""
    starts = starts or sentence_starts(words)
    ends = starts[1:] + [len(words)]
    # Döngü planı (son plan, ilk planın tekrarı) ses biterken başlığın geri geldiği an girer; son satırı bölmez.
    loop = len(plans) > 1 and bool(plans[-1].get('tekrar'))
    body = plans[:-1] if loop else plans
    by_sentence: dict[int, list[dict]] = {}
    for p in body:
        by_sentence.setdefault(p['cumle'], []).append(p)
    times: list[float] = []
    splits: dict[int, list[int]] = {}
    for p in body:
        si = p['cumle'] - 1
        group = by_sentence[p['cumle']]
        if p['cumle'] not in splits:
            splits[p['cumle']] = _line_splits(words, starts[si], ends[si], len(group))
        wi = splits[p['cumle']][group.index(p)]
        floor = FIRST_SHOT if len(times) == 1 else 0.0
        times.append(0.0 if not times else max(words[wi]['s'] - 0.1, times[-1] + 0.6, floor))
    if loop:
        times.append(max(total - LOOP_SHOT, words[-1]['e'] + 0.2, times[-1] + 0.6))
    return times + [total]


def chunks(words: list[dict], max_words: int = 2, max_chars: int = 15) -> list[list[int]]:
    """1–2 kelimelik altyazı öbekleri (Seylori karelerinde öbekler 1–2 kelime); cümle sınırını ve uzun kelimeyi aşmaz."""
    out, cur = [], []
    starts = set(sentence_starts(words))
    for i, w in enumerate(words):
        text = ' '.join(words[j]['w'] for j in cur + [i])
        if cur and (i in starts or len(cur) >= max_words or len(text) > max_chars):
            out.append(cur)
            cur = []
        cur.append(i)
        if w['w'].endswith((',', ';', ':')) and len(cur) >= 1:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


# ---------------------------------------------------------------- görüntü
class Shot:
    def __init__(self, folder: Path, plan: dict, W: int, H: int, seed: int):
        self.plan, self.W, self.H = plan, W, H
        self.rnd = random.Random(seed)
        self.video = None
        mp4 = folder / 'gorsel' / f"{plan.get('tekrar') or plan['id']}.mp4"
        png = folder / 'gorsel' / f"{plan.get('tekrar') or plan['id']}.png"
        if mp4.exists():
            self.video = self._load_video(mp4)
        self.img = self._cover(Image.open(png).convert('RGB'), 1.12)
        self.effects = plan.get('efekt', [])
        self.particles = self._make_particles()

    def _cover(self, img: Image.Image, scale: float) -> Image.Image:
        iw, ih = img.size
        k = max(self.W / iw, self.H / ih) * scale
        return img.resize((round(iw * k), round(ih * k)), Image.LANCZOS)

    def _load_video(self, mp4: Path) -> list[Image.Image]:
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(mp4), '-vf',
                              f'scale={self.W}:{self.H}:force_original_aspect_ratio=increase,crop={self.W}:{self.H},fps={FPS}',
                              '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
        n = len(raw) // (self.W * self.H * 3)
        return [Image.frombytes('RGB', (self.W, self.H), raw[i * self.W * self.H * 3:(i + 1) * self.W * self.H * 3])
                for i in range(n)]

    def _make_particles(self) -> dict:
        r, W, H = self.rnd, self.W, self.H
        parts = {}
        if 'toz' in self.effects:
            parts['toz'] = [(r.random() * W, r.random() * H, r.uniform(1.2, 3.2) * W / 1080, r.uniform(-6, 6),
                             r.uniform(-14, -4), r.uniform(0.10, 0.25), r.random() * 6.28) for _ in range(24)]
        if 'kivilcim' in self.effects:
            parts['kivilcim'] = [(r.uniform(0.2, 0.8) * W, r.uniform(0.45, 1.0) * H, r.uniform(1.5, 3.5) * W / 1080,
                                  r.uniform(-18, 18), r.uniform(-120, -50), r.uniform(0.5, 0.95), r.random() * 6.28)
                                 for _ in range(34)]
        if 'ruzgar' in self.effects:
            parts['ruzgar'] = [(r.random() * W, r.random() * H, r.uniform(1.0, 2.6) * W / 1080, r.uniform(260, 520),
                                r.uniform(-30, 30), r.uniform(0.15, 0.4), r.random() * 6.28) for _ in range(60)]
        if {'duman', 'buhar'} & set(self.effects):
            parts['duman'] = [(r.uniform(0.35, 0.65) * W, r.uniform(0.45, 0.7) * H, r.uniform(30, 70) * W / 1080,
                               r.uniform(-8, 8), r.uniform(-40, -22), r.uniform(0.05, 0.12), r.random() * 6.28)
                              for _ in range(10)]
        return parts

    def base(self, t: float, a: float, b: float, k: int) -> Image.Image:
        p = min(max((t - a) / max(b - a, 0.01), 0.0), 1.0)
        if self.video:
            i = min(int((t - a) * FPS), len(self.video) - 1)
            return self.video[i].copy()
        img = self.img
        z = 1.0 + 0.06 * p if k % 2 == 0 else 1.06 - 0.06 * p      # yakınlaş / uzaklaş
        bw, bh = img.size[0] / 1.12 / z, img.size[1] / 1.12 / z
        dx = (img.size[0] - bw) * 0.28 * (p - 0.5) * (1 if k % 3 else -1)
        dy = (img.size[1] - bh) * 0.08 * math.sin(p * math.pi)
        cx, cy = img.size[0] / 2 + dx, img.size[1] / 2 - dy
        return img.resize((self.W, self.H), Image.BILINEAR, box=(cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2))

    def overlay(self, frame: Image.Image, t: float, a: float) -> Image.Image:
        lt = t - a
        W, H = self.W, self.H
        if 'titreme' in self.effects:      # mum/ateş ışığı titremesi
            f = 1.0 + 0.035 * math.sin(lt * 17.0) * math.sin(lt * 5.3 + 1.1) + 0.015 * math.sin(lt * 41.0)
            frame = ImageEnhance.Brightness(frame).enhance(f)
        if 'ekran' in self.effects:
            frame = ImageEnhance.Brightness(frame).enhance(1.0 + 0.025 * math.sin(lt * 9.0))
        if 'isik' in self.effects:          # pencereden geçen ışık
            band = Image.new('L', (W, H), 0)
            d = ImageDraw.Draw(band)
            x = (lt * 0.45 % 1.6 - 0.3) * W
            d.polygon([(x, 0), (x + W * 0.25, 0), (x + W * 0.05, H), (x - W * 0.2, H)], fill=38)
            band = band.filter(ImageFilter.GaussianBlur(W / 18))
            frame = Image.composite(Image.new('RGB', (W, H), (255, 236, 200)), frame, band)
        if not self.particles:
            return frame
        # Duman bulanıklaştırılınca kenarı kirli griye dönmesin diye katman açık renkte başlar.
        layer = Image.new('RGBA', (W, H), (240, 234, 224, 0))
        d = ImageDraw.Draw(layer)
        for kind, items in self.particles.items():
            for (x0, y0, r, vx, vy, al, ph) in items:
                if kind == 'duman':
                    x = x0 + vx * lt + 18 * math.sin(lt * 1.3 + ph)
                    y = y0 + vy * lt
                    rr = r * (1 + lt * 0.25)
                    d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(235, 230, 222, int(255 * al)))
                    continue
                x = (x0 + vx * lt + 6 * math.sin(lt * 1.7 + ph)) % W
                y = (y0 + vy * lt) % H
                flick = 0.6 + 0.4 * math.sin(lt * 6 + ph) if kind == 'kivilcim' else 1.0
                col = (255, 170, 80) if kind == 'kivilcim' else (255, 246, 226)
                if kind == 'ruzgar':
                    d.line((x, y, x - r * 9, y - r * 0.6), fill=col + (int(255 * al),), width=max(1, int(r)))
                else:
                    d.ellipse((x - r, y - r, x + r, y + r), fill=col + (int(255 * al * flick),))
        if 'duman' in self.particles:
            layer = layer.filter(ImageFilter.GaussianBlur(W / 60))
        frame = frame.convert('RGBA')
        frame.alpha_composite(layer)
        return frame.convert('RGB')


# ---------------------------------------------------------------- yazılar
def wrap_title(text: str) -> list[str]:
    words = text.split()
    if len(text) <= 18 or len(words) < 3:
        return [text]
    best, cut = 10 ** 9, 1
    for i in range(1, len(words)):
        a, b = ' '.join(words[:i]), ' '.join(words[i:])
        score = abs(len(a) - len(b)) + (0 if len(a) <= len(b) else 2)
        if score < best:
            best, cut = score, i
    return [' '.join(words[:cut]), ' '.join(words[cut:])]


def draw_title(frame: Image.Image, title: str, underline: str | None, t: float, alpha: float, W: int) -> Image.Image:
    if alpha <= 0:
        return frame
    s = W / 1080
    font = _font('EBGaramond-Italic.ttf', int(TITLE_PX * s), 400)
    lines = wrap_title(title)
    layer = Image.new('RGBA', frame.size, INK + (0,))
    # Bulanıklaştırılacak katman hâle renginde başlar; saydam siyahla başlarsa
    # PIL ön-çarpımsız bulanıklaştırdığı için hâle kenarda kirli kahveye döner.
    glow = Image.new('RGBA', frame.size, GLOW + (0,))
    d, g = ImageDraw.Draw(layer), ImageDraw.Draw(glow)
    y0 = int(150 * s)
    for li, line in enumerate(lines):
        la = alpha * min(1.0, max(0.0, (t - 0.55 * li) / 0.3)) if t < 2 else alpha
        if la <= 0:
            continue
        tw = d.textlength(line, font=font)
        x, y = (W - tw) / 2, y0 + li * int(TITLE_PX * 1.16 * s)
        g.text((x, y), line, font=font, fill=GLOW + (int(235 * la),), stroke_width=int(16 * s),
               stroke_fill=GLOW + (int(235 * la),))
        d.text((x, y), line, font=font, fill=INK + (int(255 * la),))
        if underline and underline in line:
            ux = x + d.textlength(line[:line.index(underline)], font=font)
            uw = d.textlength(underline, font=font)
            prog = min(1.0, max(0.0, (t - 0.95) / 0.45)) if t < 3 else 1.0
            uy = y + int(TITLE_PX * 1.1 * s)
            if prog > 0:
                pts = [(ux + uw * i / 24, uy + 2.5 * s * math.sin(i / 24 * math.pi * 1.6)) for i in range(int(24 * prog) + 1)]
                if len(pts) > 1:
                    d.line(pts, fill=INK + (int(230 * la),), width=max(2, int(3.4 * s)), joint='curve')
    glow = glow.filter(ImageFilter.GaussianBlur(int(26 * s)))
    out = frame.convert('RGBA')
    out.alpha_composite(glow)
    out.alpha_composite(layer)
    return out.convert('RGB')


def draw_caption_a(frame: Image.Image, words: list[dict], chunk: list[int], t: float, W: int, H: int) -> Image.Image:
    """Karaoke: kalın yuvarlak harf, okunan kelime sarı, koyu kontur; yatayda %90 sıkıştırılmış."""
    s = W / 1080
    font = _font('Baloo2.ttf', int(104 * s), 800)
    # 'd': ekranda görünecek özgün kelime (rakam); seste birden çok kelimeye dönen sayının devamı boş gelir.
    items = [(i, tr_upper(words[i].get('d', words[i]['w']).strip('"“”‘’,;:'))) for i in chunk]
    items = [(i, p) for i, p in items if p]
    if not items:
        return frame
    parts = [p for _, p in items]
    active = [i for i, _ in items if words[i]['s'] - 0.04 <= t]
    hi = active[-1] if active else items[0][0]
    gap = int(26 * s)
    pad = int(30 * s)
    tmp = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    widths = [tmp.textlength(p, font=font) for p in parts]
    total = sum(widths) + gap * (len(parts) - 1)
    box = Image.new('RGBA', (int(total + 2 * pad), int(170 * s)), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)
    x = pad
    for (i, p), w in zip(items, widths):
        col = YELLOW if i == hi else WHITE
        d.text((x + 4 * s, pad * 0.2 + 6 * s), p, font=font, fill=(30, 18, 10, 110), stroke_width=int(10 * s),
               stroke_fill=(30, 18, 10, 110))
        d.text((x, pad * 0.2), p, font=font, fill=col, stroke_width=int(9 * s), stroke_fill=STROKE)
        x += w + gap
    bw = int(box.width * 0.9)
    maxw = int(W * 0.86)
    if bw > maxw:
        k = maxw / bw
        box = box.resize((maxw, int(box.height * k)), Image.LANCZOS)
    else:
        box = box.resize((bw, box.height), Image.LANCZOS)
    # öbek ilk geldiğinde küçük bir "pop"
    age = t - (words[chunk[0]]['s'] - 0.04)
    if 0 <= age < 0.09:
        k = 0.9 + 0.1 * age / 0.09
        box = box.resize((max(1, int(box.width * k)), max(1, int(box.height * k))), Image.LANCZOS)
    out = frame.convert('RGBA')
    out.alpha_composite(box, (int((W - box.width) / 2), int(H * 0.755 - box.height / 2)))
    return out.convert('RGB')


def draw_caption_b(frame: Image.Image, text: str, W: int, H: int) -> Image.Image:
    """Seylori'nin ilk dönem altyazısı: krem ışık hâlesi üstünde koyu serif, 1–2 satır."""
    s = W / 1080
    font = _font('EBGaramond.ttf', int(46 * s), 500)
    d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    words, lines, cur = text.split(), [], ''
    for w in words:
        trial = (cur + ' ' + w).strip()
        if d0.textlength(trial, font=font) > W * 0.62 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    lines.append(cur)
    lines = lines[:2]
    halo = Image.new('L', (W, H), 0)
    hd = ImageDraw.Draw(halo)
    cy = int(H * 0.76)
    hd.ellipse((W * 0.12, cy - 95 * s, W * 0.88, cy + 95 * s), fill=170)
    halo = halo.filter(ImageFilter.GaussianBlur(int(40 * s)))
    out = Image.composite(Image.new('RGB', (W, H), (250, 242, 226)), frame, halo)
    d = ImageDraw.Draw(out)
    for li, line in enumerate(lines):
        tw = d.textlength(line, font=font)
        y = cy - (len(lines) * 30 * s) + li * 60 * s
        d.text(((W - tw) / 2, y), line, font=font, fill=INK)
    return out


def finish(frame: Image.Image, vignette: Image.Image, grain: Image.Image) -> Image.Image:
    frame = ImageEnhance.Color(frame).enhance(SATURATION)
    frame = Image.composite(Image.new('RGB', frame.size, (36, 24, 16)), frame, vignette)
    return Image.blend(frame, grain, 0.045)


# ---------------------------------------------------------------- ses karışımı
def mix_audio(folder: Path, voice_end: float, total: float, out_wav: Path) -> None:
    voice = folder / 'ses.mp3'
    music = folder / 'muzik.mp3'
    vchain = ('[0:a]aformat=channel_layouts=stereo,highpass=f=70,equalizer=f=160:t=q:w=1:g=1.5,'
              'acompressor=threshold=0.12:ratio=2.5:attack=8:release=120:makeup=1.4,apad=pad_dur=4[v]')
    if music.exists():
        meta = json.loads((folder / 'muzik.json').read_text(encoding='utf-8')) if (folder / 'muzik.json').exists() else {}
        off = float(meta.get('baslangic', 0))
        fade_at = max(0.0, total - 1.4)
        fc = (f'{vchain};[1:a]atrim=start={off},asetpts=N/SR/TB,aformat=channel_layouts=stereo,volume=0.40,'
              f'afade=t=in:d=1.0,afade=t=out:st={fade_at:.2f}:d=1.4[m];'
              '[v]asplit=2[vo][sc];[m][sc]sidechaincompress=threshold=0.05:ratio=3:attack=30:release=450[md];'
              f'[vo][md]amix=inputs=2:duration=longest:normalize=0,atrim=0:{total:.3f},'
              'loudnorm=I=-14:TP=-1.5:LRA=11[a]')
        cmd = ['ffmpeg', '-v', 'error', '-y', '-i', str(voice), '-i', str(music), '-filter_complex', fc,
               '-map', '[a]', '-ar', '48000', str(out_wav)]
    else:
        fc = f'{vchain};[v]atrim=0:{total:.3f},loudnorm=I=-14:TP=-1.5:LRA=11[a]'
        cmd = ['ffmpeg', '-v', 'error', '-y', '-i', str(voice), '-filter_complex', fc, '-map', '[a]', '-ar', '48000',
               str(out_wav)]
    subprocess.run(cmd, check=True)


# ---------------------------------------------------------------- ana akış
def render(folder: Path, draft: bool = False) -> dict:
    h = json.loads((folder / 'hikaye.json').read_text(encoding='utf-8'))
    words = json.loads((folder / 'ses.json').read_text(encoding='utf-8'))
    W, H = (540, 960) if draft else (1080, 1920)
    voice_end = words[-1]['e']
    total = round(voice_end + TAIL, 2)
    plans = h['planlar']
    times = shot_times(plans, words, total, line_starts(h['metin'], words))
    for w, d in zip(words, display_words(h['metin'], words) or []):
        w['d'] = d
    shots = [Shot(folder, p, W, H, seed=i * 7 + 3) for i, p in enumerate(plans)]
    caps = chunks(words)
    # Öbek, kısa eslerde (<0,6 sn) bir sonraki öbek gelene kadar ekranda kalır (yoksa birkaç kare boş kalıp göz kırpar);
    # uzun eslerde ekrandan kalkar.
    cap_spans = []
    for j, c in enumerate(caps):
        a, e = words[c[0]]['s'] - 0.04, words[c[-1]]['e']
        nxt = words[caps[j + 1][0]]['s'] - 0.04 if j + 1 < len(caps) else None
        cap_spans.append((a, nxt if nxt is not None and nxt - e < 0.6 else e + 0.25, c))
    style = h.get('altyazi', 'A')
    sents = sentence_starts(words)
    sent_text = []
    for si, a in enumerate(sents):
        b = sents[si + 1] if si + 1 < len(sents) else len(words)
        shown = (w.get('d', w['w']) for w in words[a:b])
        sent_text.append((words[a]['s'], words[b - 1]['e'], ' '.join(x for x in shown if x)))
    vignette = Image.radial_gradient('L').resize((W, H)).point(lambda v: int(max(0, (v - 140) * 0.55)))
    grains = [Image.effect_noise((W // 2, H // 2), 22).resize((W, H)).convert('RGB') for _ in range(4)]
    out = folder / ('video-taslak.mp4' if draft else 'video.mp4')
    wav = folder / '.mix.wav'
    mix_audio(folder, voice_end, total, wav)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-i', str(wav), '-c:v', 'libx264', '-preset',
                           'veryfast' if draft else 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                           '-b:a', '192k', '-shortest', '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
    cover_at = 0.9
    cover = None
    for f in range(int(total * FPS)):
        t = f / FPS
        k = max(i for i in range(len(shots)) if times[i] <= t)
        frame = shots[k].base(t, times[k], times[k + 1], k)
        frame = shots[k].overlay(frame, t, times[k])
        frame = finish(frame, vignette, grains[(f // 2) % 4])
        # başlık: açılışta ve döngü planında
        if t < TITLE_END:
            frame = draw_title(frame, h['baslik'], h.get('baslik_alti_cizili'), t, min(1.0, (TITLE_END - t) / 0.3), W)
        elif plans[k].get('tekrar') and t > voice_end - 0.2:
            frame = draw_title(frame, h['baslik'], h.get('baslik_alti_cizili'), 5.0,
                               min(1.0, (t - voice_end + 0.2) / 0.4), W)
        if style == 'B':
            cur = [x for x in sent_text if x[0] - 0.05 <= t <= x[1] + 0.25]
            if cur:
                frame = draw_caption_b(frame, cur[-1][2], W, H)
        else:
            cur = [c for a, b, c in cap_spans if a <= t < b]
            if cur:
                frame = draw_caption_a(frame, words, cur[-1], t, W, H)
        if cover is None and t >= cover_at:
            cover = frame.copy()
        ff.stdin.write(frame.tobytes())
    ff.stdin.close()
    ff.wait()
    wav.unlink(missing_ok=True)
    if not draft and cover is not None:
        cover.save(folder / 'kapak.png')
        src = h.get('kaynak', '')
        music = ''
        if (folder / 'muzik.json').exists():
            m = json.loads((folder / 'muzik.json').read_text(encoding='utf-8'))
            who = f" — {m['sanatci']}" if m.get('sanatci') else ''
            music = f"\n\nMüzik: {m.get('ad', '')}{who} (Pixabay)"
        (folder / 'aciklama.txt').write_text(post_text(h['baslik'], h.get('aciklama', ''), src, music), encoding='utf-8')
    return {'video': str(out), 'sure': total, 'plan': len(shots), 'rc': ff.returncode}


PLATFORMS = (('YOUTUBE SHORTS', '#shorts'), ('TIKTOK', '#keşfet'), ('INSTAGRAM REELS', ''))


def post_text(baslik, aciklama, kaynak='', music=''):
    """Kömür'ün paylaşım tuşlarının okuduğu biçim: platform başlığı, başlık, açıklama, etiketler."""
    lines = aciklama.strip().splitlines()
    tags = lines.pop().strip() if lines and lines[-1].lstrip().startswith('#') else ''
    body = '\n'.join(lines).strip() + (f'\n\nKaynak: {kaynak}' if kaynak else '') + music
    blocks = [f"{name}\n{baslik}\n\n{body.strip()}" + (f"\n\n{(tags + ' ' + extra).strip()}" if tags or extra else '')
              for name, extra in PLATFORMS]
    return '\n\n\n'.join(blocks) + '\n'


if __name__ == '__main__':
    print(render(Path(sys.argv[1]).resolve(), draft='--taslak' in sys.argv))
