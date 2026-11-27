from worlds import Font, World

# Sokak grafitisi: tuğla duvar, sprey boya harfler, duvara yapıştırılmış afişler, eğik etiketler.
WORLD = World(
    id="grafiti",
    name="Grafiti",
    desc="tuğla duvar, sprey boya yazılar, duvara yapıştırılmış afişler (cesur fikir, kural yıkma, hızlı ipucu konuları)",
    fonts=(Font("Rubik Spray Paint", "rubikspray"), Font("Rubik", "rubik", "400 900")),
    transition="flash",
    head_chars=(17, 8),
    motion={
        "l1": '{scale: 1.6, opacity: 0, rotate: -6, duration: 0.3, ease: "power4.out"}',
        "l2": '{scale: 0, rotate: -12, duration: 0.35, ease: "back.out(2.5)"}',
        "card": '{x: -200, rotate: -8, opacity: 0, duration: 0.4, ease: "power3.out"}',
    },
    decor="""<div class="gf-tag" data-layout-allow-occlusion>KÖMÜR</div><div class="gf-drip"></div>""",
    accessory="""<g transform="translate(0 -20)"><path d="M78 100 Q80 -10 200 -14 Q320 -10 322 100 Z" fill="#e63946"/>
    <rect x="70" y="80" width="260" height="32" rx="12" fill="#b52430"/>
    <path d="M110 40 L110 90 M150 20 L150 90 M190 12 L190 90 M230 14 L230 90 M270 26 L270 90" stroke="#b52430" stroke-width="6"/>
    <circle cx="200" cy="-18" r="18" fill="#ffd60a"/></g>""",
    css="""
      :root { --ground: #6e3328; --ground-2: #8a4436; --ink: #ffffff; --accent: #39ff14; --muted: #ffd60a;
        --card: #f4f1ea; --card-ink: #161616; --good: #1fa64a; --bad: #e63946; --line: #16161633; --soft: #e2ddd2;
        --muted-ink: #555; --pill-1: #161616; --pill-2: #3a0ca3; --pill-3: #e63946; --pill-ink: #fff;
        --on-ink: #fff; --off: #e2ddd2; --off-ink: #999; --bubble: #3a0ca3; --bubble-ink: #fff;
        --paper: #fff; --accent-ink: #161616; --ok-ink: #138a3a; --sub-bg: #161616; --sub-ink: #ffd60a;
        --radius: 2px; --fx: #39ff14;
        --font-display: "Rubik Spray Paint", sans-serif; --font-body: "Rubik", sans-serif; }
      html, body { background: var(--ground); }
      .dots { background: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='140' height='128'%3E%3Crect width='140' height='128' fill='%237a3b2e'/%3E%3Crect x='8' y='8' width='60' height='54' fill='%23843f31'/%3E%3Crect x='78' y='72' width='54' height='50' fill='%236f3428'/%3E%3Cg fill='%234a2219'%3E%3Crect width='140' height='6'/%3E%3Crect y='64' width='140' height='6'/%3E%3Crect width='6' height='64'/%3E%3Crect x='70' y='64' width='6' height='64'/%3E%3C/g%3E%3C/svg%3E") 0 0 / 140px 128px; }
      .dots::after { content: ""; position: absolute; inset: 0; background: radial-gradient(ellipse 70% 50% at 50% 40%, transparent, #000a); }
      .gf-tag { position: absolute; right: 50px; top: 50px; font: 400 76px var(--font-display); color: #ff4fd8;
        transform: rotate(-8deg); text-shadow: 4px 4px 0 #000; }
      .gf-drip { position: absolute; left: 70px; top: 520px; width: 760px; height: 18px;
        background: #39ff14; border-radius: 9px; opacity: 0.85; transform: rotate(-2deg); }
      .head { top: 170px; transform: rotate(-3deg); line-height: 0.95; }
      .head span { text-shadow: 6px 6px 0 #000; }
      .l1 { font: 900 72px var(--font-body); color: #fff; -webkit-text-stroke: 3px #000; paint-order: stroke fill; letter-spacing: 2px; }
      .l2 { font: 400 150px var(--font-display); color: var(--accent); }
      .card { top: 650px; transform: rotate(-1.2deg); box-shadow: 10px 12px 0 #0007; left: 74px; right: 176px; }
      .card::before, .card::after { content: ""; position: absolute; top: -18px; width: 120px; height: 38px; background: #e9e1c9cc; }
      .card::before { left: -20px; transform: rotate(-20deg); } .card::after { right: -20px; transform: rotate(18deg); }
      .meter-label { font: 900 54px var(--font-body); } .meter-days { font: 700 40px var(--font-body); }
      .models .row { font: 600 42px var(--font-body); }
      .m { font: 900 44px var(--font-body); transform: rotate(-3deg); }
      .agent { font: 900 50px var(--font-body); }
      .bubble { font: 800 48px var(--font-body); transform: rotate(1deg); }
      .ai { font: 700 44px var(--font-body); border: 4px solid #e63946; color: #c1121f; }
      .doc { border: 4px solid #161616; } .doc b { font: 800 40px var(--font-body); }
      .sk, .li { font: 700 44px var(--font-body); } .sk span { background: #ffd60a; }
      .sk-note { font: 900 46px var(--font-body); }
      .stamp { font: 400 92px var(--font-display); background: #f4f1ea; }
      .list-title { font: 900 38px var(--font-body); letter-spacing: 4px; color: #e63946; }
      .li span { background: #161616; color: #ffd60a; font: 900 42px var(--font-body); }
      .note { font: 900 48px var(--font-body); }
      .sub span { font: 900 58px var(--font-body); transform: skewX(-6deg) rotate(-1deg); }
      #komur { left: 30px; margin-left: 0; width: 460px; bottom: -40px; }"""
)
