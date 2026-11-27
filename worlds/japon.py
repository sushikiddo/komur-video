from worlds import Font, World

# Japon baskı: el yapımı kâğıt dokusu, kırmızı mühür, lacivert dalga deseni, sade ve dengeli yerleşim.
WORLD = World(
    id="japon",
    name="Japon baskı",
    desc="Japon baskı havası, el yapımı kâğıt, kırmızı mühür, lacivert dalga deseni (sadelik, düzen, odak, disiplin konuları)",
    fonts=(Font("M PLUS Rounded 1c", "mplusrounded", "800"),),
    transition="wipe",
    head_chars=(19, 11),
    motion={
        "l1": '{opacity: 0, x: -50, duration: 0.4, ease: "power2.out"}',
        "l2": '{opacity: 0, x: -50, duration: 0.45, ease: "power2.out"}',
        "card": '{opacity: 0, x: 60, duration: 0.45, ease: "power2.out"}',
    },
    decor="""<div class="jp-sun"></div><div class="jp-waves"></div><div class="jp-seal">KÖ<br>MÜR</div>""",
    accessory="""<path d="M40 86 Q200 40 360 86 L356 110 Q200 66 44 110 Z" fill="#fff" stroke="#1f1f1f" stroke-width="4"/>
    <path d="M352 94 L392 70 M352 100 L388 124" stroke="#fff" stroke-width="16" stroke-linecap="round"/>
    <path d="M352 94 L392 70 M352 100 L388 124" stroke="#1f1f1f" stroke-width="3" stroke-linecap="round" fill="none"/>
    <circle cx="112" cy="84" r="12" fill="#c8102e"/>""",
    css="""
      :root { --ground: #efe6d2; --ground-2: #f8f2e4; --ink: #1f1f1f; --accent: #c8102e; --muted: #283a5b;
        --card: #fbf7ee; --card-ink: #1f1f1f; --good: #3a6b4a; --bad: #c8102e; --line: #1f1f1f33; --soft: #e6dcc6;
        --muted-ink: #283a5b; --pill-1: #3a6b4a; --pill-2: #283a5b; --pill-3: #c8102e; --pill-ink: #fff;
        --on-ink: #fff; --off: #e6dcc6; --off-ink: #9a8e76; --bubble: #283a5b; --bubble-ink: #fff;
        --paper: #fff; --accent-ink: #fff; --ok-ink: #3a6b4a; --sub-bg: #283a5b; --sub-ink: #fff;
        --radius: 4px; --fx: #c8102e;
        --font-display: "M PLUS Rounded 1c", sans-serif; --font-body: "M PLUS Rounded 1c", sans-serif; }
      html, body { background: radial-gradient(ellipse 90% 70% at 50% 40%, var(--ground-2), var(--ground) 85%); }
      .dots { background-image: repeating-linear-gradient(12deg, #8a7a5a0d 0 2px, transparent 2px 7px),
        repeating-linear-gradient(-20deg, #8a7a5a0a 0 1px, transparent 1px 11px); }
      .jp-sun { position: absolute; left: -160px; top: 980px; width: 520px; height: 520px; border-radius: 50%; background: #c8102e22; }
      .jp-waves { position: absolute; left: 0; right: 0; bottom: 0; height: 300px;
        background: radial-gradient(circle at 50% 100%, #283a5b 0 18px, #efe6d2 18px 26px, #283a5b 26px 36px, #efe6d2 36px 44px, #283a5b 44px 54px, transparent 54px) 0 0 / 108px 54px; }
      .jp-seal { position: absolute; right: 40px; top: 150px; width: 104px; padding: 12px 0; background: #c8102e; color: #fbf7ee;
        font: 800 36px var(--font-display); line-height: 1.15; text-align: center; border-radius: 8px; transform: rotate(4deg); }
      .head { top: 190px; text-align: left; border-left: 14px solid #c8102e; padding-left: 30px; line-height: 1.05; }
      .head span { text-shadow: none; }
      .l1 { font: 800 60px var(--font-display); color: var(--muted); letter-spacing: 6px; }
      .l2 { font: 800 116px var(--font-display); color: var(--ink); letter-spacing: 2px; }
      .card { top: 650px; border: 3px solid #1f1f1f; box-shadow: 10px 10px 0 #283a5b; }
      .card::after { content: ""; position: absolute; right: -18px; top: -18px; width: 44px; height: 44px; border-radius: 8px;
        background: #c8102e; transform: rotate(8deg); }
      .meter-label { font: 800 52px var(--font-display); } .meter-days { font: 800 40px var(--font-body); }
      .models .row { font: 800 40px var(--font-body); }
      .m { font: 800 42px var(--font-display); border-radius: 30px; min-width: 220px; }
      .agent { font: 800 46px var(--font-body); border-radius: 8px; }
      .bubble { font: 800 44px var(--font-body); border-radius: 26px 26px 4px 26px; }
      .ai { font: 800 42px var(--font-body); border: 3px solid #c8102e; color: #c8102e; }
      .doc { border: 3px solid #1f1f1f; } .doc b { font: 800 38px var(--font-body); }
      .sk, .li { font: 800 42px var(--font-body); } .sk-note { font: 800 44px var(--font-display); }
      .stamp { font: 800 84px var(--font-display); background: #fbf7ee; }
      .list-title { font: 800 36px var(--font-body); letter-spacing: 6px; }
      .li span { background: #c8102e; font: 800 40px var(--font-display); border-radius: 50%; }
      .note { font: 800 46px var(--font-display); }
      .sub span { font: 800 56px var(--font-body); border-radius: 4px; }
      #komur { left: auto; right: 30px; margin-left: 0; width: 450px; bottom: -30px; }"""
)
