from worlds import Font, World

# Karanlık sinema salonu: film şeridi kenarlar, spot ışığı, altın çerçeveli kartlar, sarı film altyazısı.
WORLD = World(
    id="sinema",
    name="Sinema",
    desc="karanlık sinema salonu, film şeridi, spot ışığı, altın yazılar (hikâye, büyük açıklama, perde arkası konuları)",
    fonts=(Font("Bebas Neue", "bebas"), Font("Oswald", "oswald", "400 700")),
    transition="iris",
    head_chars=(22, 12),
    motion={
        "l1": '{opacity: 0, duration: 0.5, ease: "power1.inOut"}',
        "l2": '{opacity: 0, scale: 1.25, duration: 0.6, ease: "power2.out"}',
        "card": '{opacity: 0, y: 40, duration: 0.5, ease: "power2.out"}',
    },
    decor="""<div class="film l"></div><div class="film r"></div><div class="spot"></div>""",
    accessory="""<g transform="rotate(-12 220 56)"><ellipse cx="220" cy="52" rx="128" ry="34" fill="#7a1f2b" stroke="#4a0f18" stroke-width="5"/>
    <rect x="214" y="6" width="12" height="22" rx="5" fill="#7a1f2b"/></g>""",
    css="""
      :root { --ground: #0c0a09; --ground-2: #3a2a14; --ink: #ffffff; --accent: #e8c37a; --muted: #e8c37a;
        --card: #120f0c; --card-ink: #f5efe4; --good: #e8c37a; --bad: #e0483a; --line: #e8c37a44; --soft: #2b241b;
        --muted-ink: #c9a96a; --pill-1: #2f5a3a; --pill-2: #2a4366; --pill-3: #7a2a22; --pill-ink: #fff;
        --on-ink: #120f0c; --off: #2b241b; --off-ink: #7a6a50; --bubble: #2b241b; --bubble-ink: #fff;
        --paper: #1a1612; --accent-ink: #120f0c; --ok-ink: #e8c37a; --sub-bg: transparent; --sub-ink: #ffe14d;
        --radius: 6px; --fx: #000;
        --font-display: "Bebas Neue", sans-serif; --font-body: "Oswald", sans-serif; }
      html, body { background: radial-gradient(ellipse 60% 45% at 50% 30%, var(--ground-2), var(--ground) 75%); }
      .dots { background: none; }
      .spot { position: absolute; left: 50%; top: -200px; width: 900px; height: 1500px; margin-left: -450px;
        background: radial-gradient(ellipse 50% 50% at 50% 30%, #fff3d014, transparent 70%); }
      .film { position: absolute; top: 0; bottom: 0; width: 46px; background:
        repeating-linear-gradient(180deg, transparent 0 22px, #0c0a09 22px 44px) 50% 0 / 20px 100% no-repeat, #2b241b; }
      .film.l { left: 0; } .film.r { right: 0; }
      .head { top: 190px; line-height: 1; }
      .head span { text-shadow: 0 6px 30px #000; }
      .l1 { font: 500 52px var(--font-body); color: var(--accent); letter-spacing: 12px; }
      .l2 { font: 400 168px var(--font-display); color: #fff; letter-spacing: 4px; }
      .card { top: 650px; border: 6px double #e8c37a; box-shadow: 0 30px 60px #000c; }
      .meter-label { font: 400 64px var(--font-display); letter-spacing: 2px; } .meter-days { font: 500 42px var(--font-body); }
      .models .row { font: 400 44px var(--font-body); }
      .m { font: 400 54px var(--font-display); letter-spacing: 2px; }
      .agent { font: 400 60px var(--font-display); letter-spacing: 2px; }
      .agent.on { background: #e8c37a; }
      .bubble { font: 500 48px var(--font-body); border: 2px solid #e8c37a66; }
      .ai { font: 500 44px var(--font-body); border: 2px solid #e0483a; color: #ffb3a8; }
      .arrow { color: #e8c37a; } .doc { border: 3px solid #e8c37a; } .doc b { font: 500 42px var(--font-body); }
      .sk, .li { font: 400 46px var(--font-body); } .sk-note { font: 400 58px var(--font-display); letter-spacing: 2px; }
      .stamp { font: 400 100px var(--font-display); background: #120f0c; letter-spacing: 6px; }
      .list-title { font: 400 50px var(--font-display); letter-spacing: 6px; }
      .li span { font: 400 50px var(--font-display); }
      .note { font: 400 62px var(--font-display); letter-spacing: 2px; }
      .sub span { font: 500 64px var(--font-body); padding: 4px 10px; -webkit-text-stroke: 8px #000; paint-order: stroke fill;
        text-shadow: 0 4px 10px #000; }
      #komur { width: 460px; margin-left: -230px; left: 48%; bottom: -30px; }"""
)
