from worlds import Font, World

# Eski gazete sayfası: sarımsı kâğıt, siyah serif manşet, ince çizgiler ve sütunlar.
WORLD = World(
    id="gazete",
    name="Gazete",
    desc="eski gazete sayfası, büyük serif manşet, sütunlar ve çizgiler (haber, duyuru, gerçek mi uydurma mı konuları)",
    fonts=(Font("Playfair Display", "playfair", "400 900"), Font("Source Serif 4", "sourceserif", "400 900")),
    transition="zoom",
    head_chars=(24, 10),
    motion={
        "l1": '{opacity: 0, scaleX: 1.6, transformOrigin: "0% 50%", duration: 0.4, ease: "power2.out"}',
        "l2": '{opacity: 0, y: -70, duration: 0.35, ease: "power4.out"}',
        "card": '{opacity: 0, x: 90, duration: 0.4, ease: "power3.out"}',
    },
    decor="""<div class="mast"><b>KÖMÜR GAZETESİ</b><span>SAYI 1 · YAPAY ZEKÂ EKİ · ÜCRETSİZ</span></div>""",
    accessory="""<g transform="translate(0 -62)"><path d="M86 108 Q90 28 200 26 Q310 28 314 108 Z" fill="#3b3530"/>
    <path d="M120 40 Q200 70 280 40" stroke="#2a2420" stroke-width="10" fill="none"/>
    <rect x="86" y="88" width="228" height="22" fill="#8c2f2f"/>
    <ellipse cx="200" cy="112" rx="170" ry="22" fill="#3b3530"/></g>""",
    css="""
      :root { --ground: #efe8d8; --ground-2: #f6f0e2; --ink: #161310; --accent: #8c2f2f; --muted: #4a443c;
        --card: #f6f0e2; --card-ink: #161310; --good: #2f5d3a; --bad: #8c2f2f; --line: #161310; --soft: #d8cfbb;
        --muted-ink: #5a5248; --pill-1: #161310; --pill-2: #161310; --pill-3: #8c2f2f; --pill-ink: #f6f0e2;
        --on-ink: #f6f0e2; --off: #d8cfbb; --off-ink: #7a7266; --bubble: #fffaf0; --bubble-ink: #161310;
        --paper: #fffaf0; --accent-ink: #f6f0e2; --ok-ink: #2f5d3a; --sub-bg: #f6f0e2; --sub-ink: #161310;
        --radius: 0px; --fx: #efe8d8;
        --font-display: "Playfair Display", serif; --font-body: "Source Serif 4", serif; }
      html, body { background: radial-gradient(ellipse 100% 80% at 50% 40%, var(--ground-2), var(--ground) 80%); }
      .dots { background-image: radial-gradient(#00000010 1px, transparent 1.5px); background-size: 6px 6px; }
      .mast { position: absolute; top: 34px; left: 40px; right: 40px; text-align: center; border-bottom: 6px double #161310;
        padding-bottom: 10px; color: #161310; }
      .mast b { display: block; font: 900 76px var(--font-display); letter-spacing: 2px; }
      .mast span { display: block; font: 700 28px var(--font-body); letter-spacing: 4px; border-top: 2px solid #161310;
        padding-top: 8px; margin-top: 6px; }
      .head { top: 230px; text-align: left; text-transform: none; line-height: 1.02; }
      .head span { text-shadow: none; }
      .l1 { font: 800 44px var(--font-body); color: var(--accent); letter-spacing: 6px; text-transform: uppercase;
        border-top: 3px solid #161310; border-bottom: 3px solid #161310; padding: 6px 0; margin-bottom: 14px; display: inline-block !important; }
      .l2 { font: 900 122px var(--font-display); color: var(--ink); }
      .card { top: 640px; border: 0; border-top: 6px double #161310; border-bottom: 6px double #161310; box-shadow: none;
        background: transparent; padding: 34px 6px; }
      .meter-label { font: 900 54px var(--font-display); } .meter-days { font: 700 40px var(--font-body); }
      .meter-track { border: 3px solid #161310; border-radius: 0; } .meter-fill { border-radius: 0; }
      .models .row { font: 600 42px var(--font-body); } .models .row + .row { border-top: 2px solid var(--line); }
      .m { font: 900 44px var(--font-display); border-radius: 0; min-width: 220px; }
      .agent { font: 900 50px var(--font-display); border-radius: 0; border: 3px solid #161310; }
      .bubble { font: italic 700 50px var(--font-body); border-radius: 0; border-left: 10px solid #161310; }
      .bubble::before { content: "“"; } .bubble::after { content: "”"; }
      .ai { font: italic 600 46px var(--font-body); border: 3px solid #8c2f2f; border-radius: 0; color: #8c2f2f; }
      .arrow { font: 800 70px "Inter", sans-serif; }
      .doc { border: 3px solid #161310; border-radius: 0; } .doc b { font: 900 40px var(--font-display); }
      .sk, .li { font: 600 46px var(--font-body); } .sk span { border-radius: 0; background: #161310; color: #f6f0e2; }
      .sk-note { font: italic 800 46px var(--font-body); }
      .stamp { font: 900 92px var(--font-display); border-radius: 0; background: #efe8d8; }
      .list-title { font: 800 38px var(--font-body); color: var(--accent); letter-spacing: 5px; }
      .li span { border-radius: 0; background: #161310; color: #f6f0e2; font: 900 44px var(--font-display); }
      .note { font: italic 800 50px var(--font-body); }
      .sub span { font: 700 58px var(--font-body); border: 3px solid #161310; border-radius: 0; }
      #komur { left: auto; right: 20px; margin-left: 0; width: 460px; bottom: -40px; }"""
)
