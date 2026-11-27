from worlds import Font, World

# Yeşil kara tahta: tebeşir yazı, silgi izleri, ahşap çerçeve ve tebeşir rafı.
WORLD = World(
    id="karatahta",
    name="Kara tahta",
    desc="yeşil kara tahta, tebeşir el yazısı, silgi izleri (ders, açıklama, adım adım anlatım konuları)",
    fonts=(Font("Caveat Brush", "caveatbrush"), Font("Caveat", "caveat", "400 700")),
    transition="wipe",
    head_chars=(19, 13),
    motion={
        "l1": '{opacity: 0, x: -30, duration: 0.5, ease: "power1.out"}',
        "l2": '{clipPath: "inset(0 100% 0 0)", duration: 0.6, ease: "power1.inOut"}',
        "card": '{opacity: 0, y: 30, duration: 0.5, ease: "power1.out"}',
    },
    decor="""<div class="smudge"></div><div class="tray"><i></i><i class="y"></i><i class="p"></i></div>""",
    accessory="""<g transform="translate(0 -40)"><rect x="140" y="60" width="120" height="44" rx="8" fill="#151515"/>
    <polygon points="200,0 340,44 200,88 60,44" fill="#1c1c1c" stroke="#333" stroke-width="4"/>
    <circle cx="200" cy="44" r="8" fill="#ffd84a"/>
    <path d="M200 44 L316 54 L316 124" stroke="#ffd84a" stroke-width="6" fill="none"/>
    <rect x="306" y="118" width="20" height="34" rx="6" fill="#ffd84a"/></g>""",
    css="""
      :root { --ground: #2c4636; --ground-2: #3a5a47; --ink: #f4f4ee; --accent: #ffe680; --muted: #d8e6dc;
        --card: #ffffff0a; --card-ink: #f4f4ee; --good: #a8f0b4; --bad: #ff9a9a; --line: #ffffff55; --soft: #ffffff22;
        --muted-ink: #c8d8cc; --pill-1: transparent; --pill-2: transparent; --pill-3: transparent; --pill-ink: #f4f4ee;
        --on-ink: #1d3326; --off: transparent; --off-ink: #ffffff66; --bubble: #ffffff14; --bubble-ink: #f4f4ee;
        --paper: #ffffff0a; --accent-ink: #1d3326; --ok-ink: #a8f0b4; --sub-bg: #1d3326cc; --sub-ink: #f4f4ee;
        --radius: 18px; --fx: #4b6e59;
        --font-display: "Caveat Brush", cursive; --font-body: "Caveat", cursive; }
      html, body { background: radial-gradient(ellipse 90% 70% at 50% 45%, var(--ground-2), var(--ground) 85%); }
      .dots { background-image: radial-gradient(#ffffff08 2px, transparent 3px); background-size: 9px 11px; }
      .smudge { position: absolute; inset: 0; background: radial-gradient(ellipse 30% 8% at 30% 33%, #ffffff12, transparent),
        radial-gradient(ellipse 25% 6% at 70% 58%, #ffffff10, transparent), radial-gradient(ellipse 35% 7% at 40% 78%, #ffffff0c, transparent); }
      .tray { position: absolute; left: 0; right: 0; bottom: 0; height: 60px; background: #7a5230;
        box-shadow: 0 -8px 0 #5e3d22; display: flex; gap: 30px; padding: 6px 80px; }
      .tray i { width: 90px; height: 22px; border-radius: 10px; background: #f4f4ee; margin-top: 8px; }
      .tray i.y { background: #ffe680; } .tray i.p { background: #ffb3c7; width: 60px; }
      body::after { content: ""; position: absolute; inset: 0; border: 26px solid #7a5230; pointer-events: none; }
      .head { top: 180px; left: 70px; text-align: left; text-transform: none; transform: rotate(-1.5deg); line-height: 1; }
      .head span { text-shadow: 0 0 6px #ffffff55; }
      .l1 { font: 400 96px var(--font-display); color: var(--ink); }
      .l2 { font: 400 140px var(--font-display); color: var(--accent); }
      .card { top: 640px; border: 4px dashed #ffffffaa; box-shadow: none; }
      .meter-label { font: 700 60px var(--font-body); } .meter-days { font: 700 48px var(--font-body); }
      .meter-track { border: 3px solid #ffffffaa; background: transparent; }
      .models .row { font: 700 50px var(--font-body); } .models .row + .row { border-top: 3px dashed var(--line); }
      .m { font: 400 54px var(--font-display); border: 3px solid currentColor; }
      .haiku { color: #a8f0b4; } .sonnet { color: #9fd3ff; } .opus { color: #ffb3a1; }
      .agent { font: 700 58px var(--font-body); border: 3px solid #f4f4ee; }
      .agent.on { background: #a8f0b4; } .agent.off { border-style: dashed; }
      .bubble { font: 700 56px var(--font-body); border: 3px solid #f4f4ee; }
      .ai { font: 700 52px var(--font-body); border: 3px dashed #ff9a9a; color: #ffc9c9; background: transparent; }
      .arrow { font: 400 80px var(--font-display); }
      .doc { border: 3px solid #f4f4ee; } .doc b { font: 700 50px var(--font-body); }
      .sk { font: 700 52px var(--font-body); } .li { font: 700 46px var(--font-body); line-height: 1.05; }
      .sk span { border-radius: 30px; } .list { gap: 16px; }
      .sk-note { font: 400 56px var(--font-display); }
      .stamp { font: 400 100px var(--font-display); background: #2c4636; }
      .list-title { font: 400 54px var(--font-display); text-transform: none; letter-spacing: 1px; }
      .li span { background: transparent; border: 3px solid #ffe680; color: #ffe680; font: 400 46px var(--font-display); }
      .note { font: 400 62px var(--font-display); }
      .sub span { font: 700 64px var(--font-body); border: 3px dashed #ffffff88; }
      #komur { left: auto; right: 40px; margin-left: 0; width: 450px; bottom: 10px; }"""
)
