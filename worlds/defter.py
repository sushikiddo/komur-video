from worlds import Font, World

# Kareli defter sayfası: mavi mürekkep el yazısı, kırmızı kenar çizgisi, fosforlu kalem vurguları.
WORLD = World(
    id="defter",
    name="Defter",
    desc="kareli defter sayfası, mavi mürekkep el yazısı, fosforlu kalem vurguları (öğrenme, ipucu, liste konuları)",
    fonts=(Font("Caveat", "caveat", "400 700"), Font("Patrick Hand", "patrickhand")),
    transition="page",
    head_chars=(13, 11),
    motion={
        "l1": '{opacity: 0, x: -60, rotate: -4, duration: 0.4, ease: "power2.out"}',
        "l2": '{opacity: 0, scale: 1.4, rotate: 3, duration: 0.4, ease: "back.out(2)"}',
        "card": '{opacity: 0, y: 60, rotate: -7, duration: 0.45, ease: "back.out(1.4)"}',
    },
    decor="""<div class="margin-line"></div><div class="holes"><i></i><i></i><i></i><i></i></div>""",
    accessory="""<g transform="rotate(-28 300 70)"><rect x="236" y="56" width="150" height="26" rx="4" fill="#ffcf33"/>
    <rect x="236" y="56" width="22" height="26" fill="#f48fb1"/><path d="M386 56 L414 69 L386 82 Z" fill="#f1d3a1"/>
    <path d="M404 64 L414 69 L404 74 Z" fill="#333"/></g>""",
    css="""
      :root { --ground: #fbf8ef; --ground-2: #fbf8ef; --ink: #1d3a8a; --accent: #d93a3a; --muted: #4f6bb0;
        --card: #fffef9; --card-ink: #1d3a8a; --good: #4caf50; --bad: #d93a3a; --line: #c9d6f0; --soft: #e4eaf7;
        --muted-ink: #6b7fae; --pill-1: #b6f2a0; --pill-2: #a8dcff; --pill-3: #ffb3c7; --pill-ink: #1d3a8a;
        --on-ink: #1d3a8a; --off: #e7e7e7; --off-ink: #9a9a9a; --bubble: #fff59d; --bubble-ink: #1d3a8a;
        --paper: #fff; --accent-ink: #1d3a8a; --ok-ink: #2e7d32; --sub-bg: #fff59dee; --sub-ink: #1d3a8a;
        --radius: 6px; --fx: #fbf8ef;
        --font-display: "Caveat", cursive; --font-body: "Patrick Hand", cursive; }
      html, body { background: #fbf8ef; }
      .dots { background-image: linear-gradient(#c9d6f0 2px, transparent 2px), linear-gradient(90deg, #c9d6f0 2px, transparent 2px);
        background-size: 54px 54px; opacity: 0.8; }
      .margin-line { position: absolute; top: 0; bottom: 0; left: 40px; width: 4px; background: #e88c8c; }
      .holes { position: absolute; left: 0; top: 0; bottom: 0; width: 30px; display: flex; flex-direction: column;
        justify-content: space-around; align-items: center; }
      .holes i { width: 22px; height: 22px; border-radius: 11px; background: #e8e2d2; box-shadow: inset 0 3px 4px #0002; }
      .head { left: 80px; top: 190px; text-align: left; text-transform: none; font-weight: 700; line-height: 0.95;
        transform: rotate(-2deg); }
      .head span { text-shadow: none; }
      .l1 { font-size: 120px; color: var(--ink); }
      .l2 { font-size: 150px; color: var(--accent); display: inline-block !important;
        background: linear-gradient(transparent 62%, #fff59d 62%, #fff59d 92%, transparent 92%); padding: 0 10px; }
      .card { left: 80px; right: 172px; top: 620px; border: 3px solid #1d3a8a; border-radius: 255px 18px 225px 18px / 18px 225px 18px 255px;
        box-shadow: 8px 10px 0 #1d3a8a22; transform: rotate(1deg); }
      .card::before { content: ""; position: absolute; top: -26px; left: 50%; width: 170px; height: 46px; margin-left: -85px;
        background: #f6e7a8cc; transform: rotate(-4deg); }
      .meter-label { font: 400 58px var(--font-body); } .meter-days { font: 400 44px var(--font-body); }
      .meter-track { border: 3px solid #1d3a8a; }
      .models .row { font: 400 46px var(--font-body); } .models .row + .row { border-top: 3px dashed var(--line); }
      .m { font: 700 58px var(--font-display); border-radius: 6px; transform: rotate(-2deg); }
      .agent { font: 400 52px var(--font-body); border: 3px solid #1d3a8a; border-radius: 12px; }
      .bubble { font: 400 52px var(--font-body); border: 3px solid #1d3a8a; border-radius: 30px 30px 6px 30px; }
      .ai { font: 400 48px var(--font-body); border: 3px solid var(--bad); color: var(--bad); }
      .arrow { font: 700 80px var(--font-display); }
      .doc { border: 3px solid #1d3a8a; border-radius: 6px; transform: rotate(-2deg); }
      .doc b { font: 400 44px var(--font-body); } .doc i { background: #c9d6f0; height: 6px; }
      .sk { font: 400 50px var(--font-body); } .li { font: 400 44px var(--font-body); line-height: 1.05; }
      .list { gap: 16px; } .sk span { background: #fff59d; border-radius: 4px; }
      .sk-note { font: 700 54px var(--font-display); }
      .stamp { font: 700 100px var(--font-display); background: transparent; border-radius: 50%; padding: 0 40px; }
      .list-title { font: 700 52px var(--font-display); letter-spacing: 0; text-transform: none; }
      .li span { background: transparent; border: 3px solid #d93a3a; color: #d93a3a; font: 700 48px var(--font-display); }
      .note { font: 700 60px var(--font-display); }
      .sub span { font: 400 60px var(--font-body); border-radius: 4px; padding: 6px 26px; transform: rotate(-1deg); }
      #komur { left: auto; right: -10px; margin-left: 0; width: 470px; bottom: -40px; }"""
)
