from worlds import Font, World

# İsviçre afişi: kırık beyaz zemin, kalın siyah grotesk, kırmızı geometrik bloklar, sert ızgara.
WORLD = World(
    id="poster",
    name="Afiş",
    desc="İsviçre tarzı afiş, kalın siyah yazı, kırmızı geometrik bloklar, sert ızgara (net kural, tek büyük fikir, karşılaştırma konuları)",
    fonts=(Font("Archivo Black", "archivoblack"), Font("Archivo", "archivo", "400 900")),
    transition="page",
    head_chars=(22, 10),
    motion={
        "l1": '{x: -120, opacity: 0, duration: 0.35, ease: "power4.out"}',
        "l2": '{yPercent: 100, opacity: 0, duration: 0.4, ease: "power4.out"}',
        "card": '{xPercent: -30, opacity: 0, duration: 0.4, ease: "power4.out"}',
    },
    decor="""<div class="ps-circle"></div><div class="ps-bar"></div><div class="ps-cols"></div>""",
    accessory="""<g transform="translate(0 6)"><polygon points="200,352 132,322 132,392" fill="#e63312" stroke="#111" stroke-width="5"/>
    <polygon points="200,352 268,322 268,392" fill="#e63312" stroke="#111" stroke-width="5"/>
    <rect x="186" y="338" width="28" height="28" rx="4" fill="#b32510" stroke="#111" stroke-width="5"/></g>""",
    css="""
      :root { --ground: #f2efe8; --ground-2: #f2efe8; --ink: #111111; --accent: #e63312; --muted: #111;
        --card: #ffffff; --card-ink: #111111; --good: #111111; --bad: #e63312; --line: #111111; --soft: #e4e0d6;
        --muted-ink: #555; --pill-1: #111; --pill-2: #2f4fd8; --pill-3: #e63312; --pill-ink: #fff;
        --on-ink: #fff; --off: #e4e0d6; --off-ink: #999; --bubble: #111; --bubble-ink: #fff;
        --paper: #f2efe8; --accent-ink: #fff; --ok-ink: #111; --sub-bg: #111; --sub-ink: #fff;
        --radius: 0px; --fx: #e63312;
        --font-display: "Archivo Black", sans-serif; --font-body: "Archivo", sans-serif; }
      html, body { background: var(--ground); }
      .dots { background: none; }
      .ps-cols { position: absolute; inset: 0; background-image: linear-gradient(90deg, #11111112 2px, transparent 2px);
        background-size: 180px 100%; background-position: 60px 0; }
      .ps-circle { position: absolute; right: -140px; top: 60px; width: 460px; height: 460px; border-radius: 50%; background: #e63312; }
      .ps-bar { position: absolute; left: 0; top: 1520px; width: 520px; height: 60px; background: #111; }
      .head { top: 200px; text-align: left; line-height: 0.92; letter-spacing: -2px; }
      .head span { text-shadow: none; }
      .l1 { font: 800 50px var(--font-body); color: var(--accent); letter-spacing: 4px; margin-bottom: 14px; }
      .l2 { font: 400 116px var(--font-display); color: var(--ink); }
      .card { top: 640px; border-left: 18px solid #e63312; box-shadow: 16px 16px 0 #111; }
      .meter-label { font: 400 54px var(--font-display); } .meter-days { font: 700 40px var(--font-body); }
      .meter-track, .meter-fill { border-radius: 0; } .meter-fill { background: #111; }
      .models .row { font: 600 42px var(--font-body); } .models .row + .row { border-top: 4px solid var(--line); }
      .m { font: 400 40px var(--font-display); border-radius: 0; min-width: 220px; }
      .agent { font: 400 48px var(--font-display); border-radius: 0; }
      .bubble { font: 700 50px var(--font-body); border-radius: 0; }
      .ai { font: 700 46px var(--font-body); border: 4px solid #e63312; color: #e63312; border-radius: 0; }
      .doc { border: 4px solid #111; border-radius: 0; } .doc b { font: 400 40px var(--font-display); }
      .doc i { border-radius: 0; }
      .sk, .li { font: 600 46px var(--font-body); } .sk span { background: #e63312; border-radius: 0; }
      .sk-note { font: 400 44px var(--font-display); }
      .stamp { font: 400 86px var(--font-display); border-radius: 0; background: #f2efe8; }
      .list-title { font: 800 38px var(--font-body); color: #e63312; letter-spacing: 5px; }
      .li span { background: #111; color: #fff; border-radius: 0; font: 400 40px var(--font-display); }
      .note { font: 400 48px var(--font-display); }
      .sub span { font: 800 58px var(--font-body); border-radius: 0; }
      #komur { left: auto; right: 30px; margin-left: 0; width: 460px; bottom: -40px; }"""
)
