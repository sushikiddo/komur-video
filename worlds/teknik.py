from worlds import Font, World

# Mavi teknik çizim kâğıdı: beyaz çizgiler, ölçü okları, köşede başlık kutusu.
WORLD = World(
    id="teknik",
    name="Teknik çizim",
    desc="mavi teknik çizim kâğıdı, beyaz çizgiler, ölçü okları (mimari, plan, nasıl çalışır konuları)",
    fonts=(Font("Space Mono", "spacemono", "700"), Font("Space Grotesk", "spacegrotesk", "400 700")),
    transition="wipe",
    head_chars=(16, 12),
    motion={
        "l1": '{scaleX: 0, transformOrigin: "0% 50%", duration: 0.4, ease: "power2.inOut"}',
        "l2": '{clipPath: "inset(0 100% 0 0)", duration: 0.5, ease: "power2.inOut"}',
        "card": '{clipPath: "inset(0 0 100% 0)", duration: 0.55, ease: "power2.inOut"}',
    },
    decor="""<div class="bp-title"><b>KÖMÜR STÜDYO</b><span>ÇİZİM NO 01 · ÖLÇEK 1:1</span></div>
      <div class="bp-dim bp-dim-v"></div><div class="bp-dim bp-dim-h"></div>""",
    accessory="""<g transform="translate(0 -66)"><path d="M70 132 Q76 22 200 18 Q324 22 330 132 Z" fill="#ffc400" stroke="#b38700" stroke-width="6"/>
    <rect x="40" y="124" width="320" height="26" rx="13" fill="#ffc400" stroke="#b38700" stroke-width="6"/>
    <path d="M200 20 L200 122" stroke="#b38700" stroke-width="10"/></g>""",
    css="""
      :root { --ground: #0b3d91; --ground-2: #0f4fb5; --ink: #ffffff; --accent: #9fe3ff; --muted: #cfe3ff;
        --card: #0b3d91; --card-ink: #ffffff; --good: #9fe3ff; --bad: #ffb199; --line: #ffffff55; --soft: #ffffff22;
        --muted-ink: #cfe3ff; --pill-1: transparent; --pill-2: transparent; --pill-3: transparent; --pill-ink: #fff;
        --on-ink: #0b3d91; --off: transparent; --off-ink: #ffffff77; --bubble: #0f4fb5; --bubble-ink: #fff;
        --paper: #0b3d91; --accent-ink: #0b3d91; --ok-ink: #9fe3ff; --sub-bg: #0b3d91; --sub-ink: #fff;
        --radius: 0px; --fx: #dbe9ff;
        --font-display: "Space Mono", monospace; --font-body: "Space Grotesk", sans-serif; }
      html, body { background: radial-gradient(ellipse 90% 70% at 50% 50%, var(--ground-2), var(--ground) 80%); }
      .dots { background-image: linear-gradient(#ffffff38 2px, transparent 2px), linear-gradient(90deg, #ffffff38 2px, transparent 2px),
        linear-gradient(#ffffff14 1px, transparent 1px), linear-gradient(90deg, #ffffff14 1px, transparent 1px);
        background-size: 120px 120px, 120px 120px, 24px 24px, 24px 24px; }
      .bp-title { position: absolute; right: 40px; bottom: 40px; width: 420px; border: 3px solid #fff;
        font: 700 30px var(--font-display); color: #fff; }
      .bp-title b { display: block; padding: 10px 16px; border-bottom: 3px solid #fff; font-size: 32px; }
      .bp-title span { display: block; padding: 10px 16px; }
      .bp-dim { position: absolute; border: 0 dashed #ffffffaa; }
      .bp-dim-v { left: 30px; top: 600px; height: 560px; border-left-width: 3px; }
      .bp-dim-h { left: 60px; right: 160px; top: 560px; border-top-width: 3px; }
      .head { top: 170px; text-align: left; border: 3px solid #fff; padding: 18px 26px; background: #0b3d91cc;
        line-height: 1.1; }
      .head span { text-shadow: none; }
      .l1 { font: 700 70px var(--font-display); color: var(--muted); letter-spacing: 6px; }
      .l2 { font: 700 104px var(--font-display); color: #fff; }
      .card { top: 640px; border: 3px solid #fff; box-shadow: none; padding: 40px 40px; }
      .card::before, .card::after { content: ""; position: absolute; width: 40px; height: 40px; border: 0 solid #9fe3ff; }
      .card::before { top: -14px; left: -14px; border-top-width: 6px; border-left-width: 6px; }
      .card::after { bottom: -14px; right: -14px; border-bottom-width: 6px; border-right-width: 6px; }
      .meter-label { font: 700 52px var(--font-display); } .meter-days { font: 700 38px var(--font-display); }
      .meter-track, .meter-fill { border-radius: 0; } .meter-track { border: 3px solid #fff; }
      .models .row { font: 500 42px var(--font-body); } .models .row + .row { border-top: 3px dashed var(--line); }
      .m { font: 700 44px var(--font-display); border: 3px solid #fff; border-radius: 0; min-width: 220px; }
      .agent { font: 700 46px var(--font-display); border: 3px solid #fff; border-radius: 0; }
      .agent.on { background: #fff; } .agent.off { border-style: dashed; }
      .bubble { font: 700 48px var(--font-body); border: 3px solid #fff; border-radius: 0; }
      .ai { font: 700 46px var(--font-body); border: 3px dashed #ffb199; color: #ffd2c4; border-radius: 0; }
      .arrow { color: #fff; } .doc { width: 580px; border: 3px solid #fff; border-radius: 0; } .doc b { font: 700 40px var(--font-display); }
      .doc i { background: #ffffff44; border-radius: 0; height: 6px; }
      .sk, .li { font: 500 46px var(--font-body); } .sk span { border-radius: 0; font-family: var(--font-display); }
      .sk-note { font: 700 42px var(--font-display); }
      .stamp { font: 700 74px var(--font-display); border-radius: 0; border-width: 6px; color: #ffb199; border-color: #ffb199; }
      .list-title { font: 700 36px var(--font-display); color: var(--muted-ink); }
      .li span { border-radius: 0; font: 700 42px var(--font-display); }
      .note { font: 700 46px var(--font-display); }
      .sub span { font: 700 56px var(--font-body); border: 3px solid #fff; border-radius: 0; }
      #komur { left: 70px; margin-left: 0; width: 440px; bottom: -40px; }"""
)
