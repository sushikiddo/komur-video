from worlds import Font, World

# Derin uzay: yıldızlar, mor bulutsu, halkalı gezegen; kartlar camdan paneller gibi süzülür.
WORLD = World(
    id="uzay",
    name="Uzay",
    desc="derin uzay, yıldızlar ve halkalı gezegen, cam paneller (gelecek, büyük fikir, yeni model konuları)",
    fonts=(Font("Exo 2", "exo2", "300 900"),),
    transition="flash",
    head_chars=(16, 10),
    motion={
        "l1": '{opacity: 0, scaleX: 1.8, duration: 0.5, ease: "power3.out"}',
        "l2": '{opacity: 0, scale: 0.6, y: 40, duration: 0.5, ease: "power3.out"}',
        "card": '{opacity: 0, y: 80, rotateX: 25, duration: 0.55, ease: "power3.out"}',
    },
    decor="""<div class="planet"><i></i></div><div class="stars2"></div>""",
    accessory="""<circle cx="200" cy="215" r="196" fill="#bfe3ff22" stroke="#e6f3ff" stroke-width="10"/>
    <path d="M70 110 Q120 50 190 40" stroke="#ffffffaa" stroke-width="14" fill="none" stroke-linecap="round"/>
    <rect x="70" y="372" width="260" height="40" rx="20" fill="#d9e2ee" stroke="#8c9bb0" stroke-width="5"/>""",
    css="""
      :root { --ground: #03041a; --ground-2: #2a1260; --ink: #eef2ff; --accent: #8fd3ff; --muted: #b9b4ff;
        --card: #ffffff12; --card-ink: #eef2ff; --good: #6dffb0; --bad: #ff6b8b; --line: #ffffff2a; --soft: #ffffff1e;
        --muted-ink: #b9b4ff; --pill-1: #13644a; --pill-2: #2246a8; --pill-3: #8a2b52; --pill-ink: #fff;
        --on-ink: #032015; --off: #ffffff14; --off-ink: #8c8fb8; --bubble: #3b2a9e; --bubble-ink: #fff;
        --paper: #0d0f2e; --accent-ink: #03041a; --ok-ink: #6dffb0; --sub-bg: #03041acc; --sub-ink: #fff;
        --radius: 28px; --fx: #dfe8ff;
        --font-display: "Exo 2", sans-serif; --font-body: "Exo 2", sans-serif; }
      html, body { background: radial-gradient(ellipse 70% 45% at 30% 30%, #4b1d8a 0%, transparent 70%),
        radial-gradient(ellipse 60% 40% at 80% 70%, #0c3a7a 0%, transparent 70%), var(--ground); }
      .dots { background-image: radial-gradient(#ffffffcc 1.6px, transparent 2px), radial-gradient(#ffffff88 1px, transparent 1.5px);
        background-size: 140px 160px, 60px 70px; background-position: 0 0, 30px 20px; }
      .stars2 { position: absolute; inset: 0; background-image: radial-gradient(#cfe3ff 2.6px, transparent 3px);
        background-size: 330px 290px; background-position: 120px 80px; }
      .planet { position: absolute; right: -120px; top: 1400px; width: 420px; height: 420px; border-radius: 50%;
        background: radial-gradient(circle at 35% 30%, #ffb38a, #c9506a 55%, #4a1a4a 100%); }
      .planet i { position: absolute; left: -90px; right: -90px; top: 170px; height: 80px; border-radius: 50%;
        border: 14px solid #ffd9b8aa; transform: rotate(-16deg); }
      .head { top: 190px; }
      .head span { text-shadow: 0 0 30px #8fd3ff66; }
      .l1 { font: 300 66px var(--font-display); color: var(--muted); letter-spacing: 14px; }
      .l2 { font: 900 128px var(--font-display); color: #fff; letter-spacing: 2px; }
      .card { top: 620px; border: 2px solid #a8c8ff77; box-shadow: 0 30px 80px #000a, inset 0 1px 0 #ffffff55; }
      .meter-label { font: 800 54px var(--font-body); } .meter-days { font: 600 40px var(--font-body); }
      .models .row { font: 500 44px var(--font-body); }
      .m { font: 800 44px var(--font-display); border-radius: 30px; min-width: 230px; }
      .agent { font: 800 50px var(--font-body); border-radius: 30px; }
      .agent.on { box-shadow: 0 0 30px #6dffb099; }
      .bubble { font: 700 50px var(--font-body); }
      .ai { font: 600 46px var(--font-body); border: 2px solid #ff6b8b; color: #ffd0da; }
      .arrow { color: var(--accent); }
      .doc { border: 2px solid #a8c8ff; } .doc b { font: 800 42px var(--font-body); }
      .sk, .li { font: 500 46px var(--font-body); }
      .stamp { font: 900 86px var(--font-display); background: #03041a; }
      .list-title { font: 700 38px var(--font-body); letter-spacing: 6px; }
      .li span { font: 900 42px var(--font-display); }
      .note { font: 800 48px var(--font-body); }
      .sub span { font: 700 60px var(--font-body); border: 2px solid #a8c8ff55; border-radius: 30px; }
      #komur { width: 470px; margin-left: -235px; left: 44%; bottom: -30px; }"""
)
