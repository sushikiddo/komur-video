from worlds import Font, World

# 80'ler vaporwave: pembe-mor gün batımı, çizgili güneş, ızgara zemin, eski işletim sistemi pencereleri.
WORLD = World(
    id="vaporwave",
    name="Vaporwave",
    desc="pembe-mor gün batımı, çizgili güneş, ızgara zemin, 80'ler bilgisayar pencereleri (eski-yeni, retro, eğlenceli konular)",
    fonts=(Font("Righteous", "righteous"), Font("Quicksand", "quicksand", "400 700")),
    transition="zoom",
    head_chars=(14, 10),
    motion={
        "l1": '{x: -220, opacity: 0, skewX: -20, duration: 0.45, ease: "power3.out"}',
        "l2": '{x: 220, opacity: 0, skewX: 20, duration: 0.45, ease: "power3.out"}',
        "card": '{y: -90, opacity: 0, duration: 0.6, ease: "bounce.out"}',
    },
    decor="""<div class="vw-sun"></div><div class="vw-grid"></div>""",
    accessory="""<path d="M70 190 L330 190 L318 250 Q300 270 250 262 Q214 256 206 220 L194 220 Q186 256 150 262 Q100 270 82 250 Z"
      fill="url(#vwlens)" stroke="#111" stroke-width="7"/>
    <defs><linearGradient id="vwlens" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff6ac1"/>
      <stop offset="1" stop-color="#2b0f54"/></linearGradient></defs>
    <line x1="70" y1="196" x2="28" y2="184" stroke="#111" stroke-width="8"/><line x1="330" y1="196" x2="372" y2="184" stroke="#111" stroke-width="8"/>""",
    css="""
      :root { --ground: #1a0a3a; --ground-2: #ff6ac1; --ink: #ffffff; --accent: #ffe66b; --muted: #ffd1f0;
        --card: #1a0a3aee; --card-ink: #fff3fd; --good: #66ffd9; --bad: #ff5c8a; --line: #ff6ac155; --soft: #3b1f6b;
        --muted-ink: #ffb3e6; --pill-1: #0aa38a; --pill-2: #5b3de0; --pill-3: #e0306e; --pill-ink: #fff;
        --on-ink: #10302a; --off: #3b1f6b; --off-ink: #9b86c9; --bubble: #5b3de0; --bubble-ink: #fff;
        --paper: #2a1452; --accent-ink: #1a0a3a; --ok-ink: #66ffd9; --sub-bg: #ff6ac1; --sub-ink: #1a0a3a;
        --radius: 0px; --fx: #ff6ac1;
        --font-display: "Righteous", sans-serif; --font-body: "Quicksand", sans-serif; }
      html, body { background: linear-gradient(180deg, #1a0a3a 0%, #4b1680 38%, #c53c9e 62%, #ff9a6b 74%, #1a0a3a 74.2%); }
      .dots { background-image: radial-gradient(#ffffff55 1.5px, transparent 2px); background-size: 90px 110px;
        -webkit-mask-image: linear-gradient(#000 0 50%, transparent 70%); mask-image: linear-gradient(#000 0 50%, transparent 70%); }
      .vw-sun { position: absolute; left: 50%; top: 1060px; width: 560px; height: 280px; margin-left: -280px;
        border-radius: 280px 280px 0 0; background: repeating-linear-gradient(180deg, #ffe66b 0 26px, transparent 26px 36px),
        linear-gradient(#ffe66b, #ff6ac1); -webkit-mask-image: repeating-linear-gradient(180deg, #000 0 30px, transparent 30px 38px);
        mask-image: repeating-linear-gradient(180deg, #000 0 30px, transparent 30px 38px); opacity: 0.9; }
      .vw-grid { position: absolute; left: -400px; right: -400px; bottom: -40px; height: 560px; transform-origin: 50% 0;
        transform: perspective(500px) rotateX(58deg);
        background-image: linear-gradient(#ff6ac1 3px, transparent 3px), linear-gradient(90deg, #ff6ac1 3px, transparent 3px);
        background-size: 90px 90px; }
      .head { top: 180px; line-height: 1; font-style: italic; }
      .head span { text-shadow: 6px 6px 0 #00e5ff, 12px 12px 0 #ff6ac155; }
      .l1 { font: 400 96px var(--font-display); color: #fff; }
      .l2 { font: 400 136px var(--font-display); color: var(--accent); }
      .card { top: 660px; border: 4px solid #ff6ac1; box-shadow: 12px 12px 0 #00e5ff; padding-top: 40px; }
      .card::before { content: "kömür.exe"; position: absolute; left: -4px; right: -4px; top: -58px; height: 58px;
        background: linear-gradient(90deg, #5b3de0, #ff6ac1); border: 4px solid #ff6ac1; color: #fff;
        font: 700 30px var(--font-body); padding: 8px 18px; }
      .card::after { content: "✕"; position: absolute; right: 14px; top: -48px; width: 38px; height: 38px; background: #ffe66b;
        color: #1a0a3a; font: 700 26px "Inter", sans-serif; display: flex; align-items: center; justify-content: center; }
      .meter-label { font: 700 56px var(--font-body); } .meter-days { font: 700 42px var(--font-body); }
      .models .row { font: 700 44px var(--font-body); }
      .m { font: 400 46px var(--font-display); min-width: 220px; }
      .agent { font: 700 52px var(--font-body); border: 3px solid #ff6ac1; }
      .bubble { font: 700 50px var(--font-body); border: 3px solid #00e5ff; }
      .ai { font: 700 46px var(--font-body); border: 3px solid #ff5c8a; color: #ffd6e3; }
      .arrow { color: #66ffd9; } .doc { border: 3px solid #00e5ff; } .doc b { font: 700 42px var(--font-body); }
      .sk, .li { font: 700 46px var(--font-body); } .sk-note { font: 700 46px var(--font-body); }
      .stamp { font: 400 86px var(--font-display); background: #1a0a3a; }
      .list-title { font: 700 38px var(--font-body); letter-spacing: 5px; }
      .li span { font: 400 44px var(--font-display); }
      .note { font: 700 50px var(--font-body); }
      .sub span { font: 700 60px var(--font-body); border-radius: 0; box-shadow: 8px 8px 0 #00e5ff; }
      #komur { width: 470px; margin-left: -235px; left: 50%; bottom: -30px; }"""
)
