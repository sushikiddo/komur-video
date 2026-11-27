from worlds import Font, World

# Su altı: derinleşen mavi, ışık huzmeleri, kabarcıklar, yosunlar; her şey aşağıdan süzülerek gelir.
WORLD = World(
    id="okyanus",
    name="Okyanus",
    desc="su altı, ışık huzmeleri, kabarcıklar ve yosunlar, yukarı süzülen kartlar (derinlemesine inceleme, keşif, sakin anlatım konuları)",
    fonts=(Font("Baloo 2", "baloo2", "400 800"), Font("Nunito", "nunito", "400 900")),
    transition="flash",
    head_chars=(18, 11),
    motion={
        "l1": '{y: 60, opacity: 0, duration: 0.6, ease: "sine.out"}',
        "l2": '{y: 80, opacity: 0, duration: 0.7, ease: "sine.out"}',
        "card": '{y: 120, opacity: 0, duration: 0.7, ease: "sine.out"}',
    },
    decor="""<div class="oc-rays"></div><div class="oc-bub b1"></div><div class="oc-bub b2"></div><div class="oc-bub b3"></div>
      <div class="oc-bub b4"></div><div class="oc-weed w1"></div><div class="oc-weed w2"></div><div class="oc-weed w3"></div>""",
    accessory="""<rect x="70" y="162" width="260" height="110" rx="46" fill="#9ee8ff44" stroke="#ffb703" stroke-width="12"/>
    <line x1="200" y1="166" x2="200" y2="268" stroke="#ffb703" stroke-width="8"/>
    <path d="M330 210 L362 210 L362 40" stroke="#ffb703" stroke-width="16" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
    <rect x="350" y="22" width="24" height="30" rx="6" fill="#fb8500"/>""",
    css="""
      :root { --ground: #02243d; --ground-2: #0a6a8a; --ink: #ffffff; --accent: #ffe08a; --muted: #bff3ff;
        --card: #f4fcff; --card-ink: #08324d; --good: #1fbf8f; --bad: #ff6b6b; --line: #08324d22; --soft: #d6eef7;
        --muted-ink: #3d6a85; --pill-1: #1fbf8f; --pill-2: #1d7fd1; --pill-3: #ff6b6b; --pill-ink: #fff;
        --on-ink: #fff; --off: #d6eef7; --off-ink: #8aa9bb; --bubble: #1d7fd1; --bubble-ink: #fff;
        --paper: #fff; --accent-ink: #08324d; --ok-ink: #138a67; --sub-bg: #00203acc; --sub-ink: #fff;
        --radius: 40px; --fx: #bff3ff;
        --font-display: "Baloo 2", sans-serif; --font-body: "Nunito", sans-serif; }
      html, body { background: linear-gradient(180deg, #1690b0 0%, #0a6a8a 25%, #04446a 60%, var(--ground) 100%); }
      .dots { background-image: radial-gradient(#ffffff22 1.5px, transparent 2px); background-size: 50px 70px; }
      .oc-rays { position: absolute; left: -200px; right: -200px; top: -100px; height: 1300px; transform: rotate(14deg);
        background: repeating-linear-gradient(90deg, #ffffff14 0 60px, transparent 60px 190px);
        -webkit-mask-image: linear-gradient(#000, transparent 85%); mask-image: linear-gradient(#000, transparent 85%); }
      .oc-bub { position: absolute; border-radius: 50%; border: 4px solid #ffffff88; background: #ffffff18; }
      .oc-bub.b1 { left: 980px; top: 700px; width: 40px; height: 40px; } .oc-bub.b2 { left: 940px; top: 800px; width: 24px; height: 24px; }
      .oc-bub.b3 { left: 990px; top: 900px; width: 54px; height: 54px; } .oc-bub.b4 { left: 30px; top: 560px; width: 30px; height: 30px; }
      .oc-weed { position: absolute; bottom: -20px; width: 60px; border-radius: 40px 40px 0 0; background: #1fbf8f; transform-origin: 50% 100%; }
      .oc-weed.w1 { left: 600px; height: 360px; transform: rotate(6deg); } .oc-weed.w2 { left: 680px; height: 260px; background: #138a67; transform: rotate(-8deg); }
      .oc-weed.w3 { left: 960px; height: 420px; background: #138a67; transform: rotate(-4deg); }
      .head { top: 180px; line-height: 0.95; }
      .head span { text-shadow: 0 6px 20px #00203a88; line-height: 1; }
      .l1 { font: 700 84px var(--font-display); color: #fff; }
      .l2 { font: 800 136px var(--font-display); color: var(--accent); }
      .card { top: 640px; border: 5px solid #7fd8ff; box-shadow: 0 20px 50px #00203a99; }
      .meter-label { font: 800 56px var(--font-display); } .meter-days { font: 800 42px var(--font-body); }
      .models .row { font: 700 44px var(--font-body); }
      .m { font: 800 48px var(--font-display); border-radius: 30px; }
      .agent { font: 800 54px var(--font-display); border-radius: 30px; }
      .bubble { font: 800 48px var(--font-body); }
      .ai { font: 800 44px var(--font-body); border: 4px solid #ff6b6b; color: #d64545; }
      .doc { border: 4px solid #7fd8ff; border-radius: 20px; } .doc b { font: 800 42px var(--font-display); }
      .sk, .li { font: 700 46px var(--font-body); } .sk span { background: #ffb703; }
      .sk-note { font: 800 48px var(--font-display); }
      .stamp { font: 800 90px var(--font-display); background: #f4fcff; }
      .list-title { font: 800 38px var(--font-body); letter-spacing: 4px; }
      .li span { background: #1d7fd1; color: #fff; font: 800 44px var(--font-display); }
      .note { font: 800 52px var(--font-display); }
      .sub span { font: 800 60px var(--font-body); border-radius: 30px; }
      #komur { width: 460px; margin-left: -230px; left: 44%; bottom: -30px; }"""
)
