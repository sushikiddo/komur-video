from worlds import Font, World

# Siyah terminal ekranı, yeşil fosfor yazı; başlık komut satırı gibi soldan yazılır.
WORLD = World(
    id="terminal",
    name="Terminal",
    desc="siyah terminal ekranı, yeşil fosfor yazı, komut satırı gibi yazılan başlıklar (kod, komut, ajan konuları)",
    fonts=(Font("JetBrains Mono", "jetbrains", "400 800"),),
    transition="glitch",
    head_chars=(21, 14),
    motion={
        "l1": '{clipPath: "inset(0 100% 0 0)", duration: 0.45, ease: "steps(14)"}',
        "l2": '{clipPath: "inset(0 100% 0 0)", duration: 0.5, ease: "steps(12)"}',
        "card": '{scaleY: 0, transformOrigin: "50% 0%", duration: 0.28, ease: "steps(7)"}',
    },
    decor="""<div class="term-bar"><i></i><i></i><i></i><span>kömür@claude: ~/video</span></div>""",
    accessory="""<path d="M44 236 Q40 30 200 22 Q360 30 356 236" fill="none" stroke="#1d2620" stroke-width="22" stroke-linecap="round"/>
    <rect x="14" y="196" width="62" height="118" rx="26" fill="#1d2620" stroke="#3dff7a" stroke-width="5"/>
    <rect x="324" y="196" width="62" height="118" rx="26" fill="#1d2620" stroke="#3dff7a" stroke-width="5"/>
    <circle cx="45" cy="226" r="7" fill="#3dff7a"/>""",
    css="""
      :root { --ground: #030704; --ground-2: #0b1a0e; --ink: #d6ffe0; --accent: #3dff7a; --muted: #6fbf85;
        --card: #06120a; --card-ink: #c8ffd6; --good: #3dff7a; --bad: #ff5f56; --line: #1f5a31; --soft: #133b20;
        --muted-ink: #5fae75; --pill-1: #0f3d1f; --pill-2: #0b3140; --pill-3: #3d2a0b; --pill-ink: #d6ffe0;
        --on-ink: #021a08; --off: #16241a; --off-ink: #4f6f58; --bubble: #0f3d1f; --bubble-ink: #d6ffe0;
        --paper: #030b05; --accent-ink: #021a08; --ok-ink: #3dff7a; --sub-bg: #000; --sub-ink: #3dff7a;
        --radius: 6px; --fx: #3dff7a;
        --font-display: "JetBrains Mono", monospace; --font-body: "JetBrains Mono", monospace; }
      html, body { background: radial-gradient(ellipse 80% 70% at 50% 45%, var(--ground-2), var(--ground) 75%); }
      .dots { background-image: repeating-linear-gradient(0deg, #3dff7a0d 0 2px, transparent 2px 6px); background-size: auto; }
      .term-bar { position: absolute; top: 60px; left: 40px; right: 40px; height: 64px; border: 3px solid #1f5a31;
        border-radius: 10px; display: flex; align-items: center; gap: 16px; padding: 0 24px; background: #06120a;
        font: 600 30px var(--font-body); color: #5fae75; }
      .term-bar i { width: 22px; height: 22px; border-radius: 11px; background: #ff5f56; }
      .term-bar i:nth-child(2) { background: #ffbd2e; } .term-bar i:nth-child(3) { background: #27c93f; }
      .term-bar span { margin-left: 18px; }
      .head { top: 190px; text-align: left; font-weight: 800; text-transform: none; line-height: 1.15; }
      .head span { text-shadow: 0 0 18px #3dff7a66; }
      .l1 { font-size: 64px; color: var(--muted); } .l1::before { content: "$ "; color: var(--accent); }
      .l2 { font-size: 96px; color: var(--accent); } .l2::after { content: "█"; font-size: 0.8em; margin-left: 8px; }
      .card { top: 600px; border: 3px solid #1f5a31; box-shadow: 0 0 0 2px #030704, 0 0 40px #3dff7a22;
        padding: 40px 40px; }
      .card::before { content: "// çıktı"; position: absolute; top: -22px; left: 30px; background: var(--ground);
        padding: 0 12px; font: 600 28px var(--font-body); color: var(--muted-ink); }
      .m { font: 800 40px var(--font-body); border: 2px solid #3dff7a55; border-radius: 4px; min-width: 210px; }
      .models .row { font-size: 38px; } .models .row + .row { border-top-style: solid; }
      .agent { border-radius: 4px; font-size: 44px; border: 2px solid #3dff7a44; }
      .bubble { border-radius: 4px; border: 2px solid #3dff7a; font-size: 44px; }
      .bubble::before { content: "> "; color: var(--accent); }
      .ai { border-radius: 4px; border-width: 2px; border-color: #ff5f56; color: #ffb3ae; font-size: 42px; }
      .doc { border-radius: 4px; border-width: 2px; border-color: #3dff7a; }
      .doc b { font-size: 36px; }
      .sk, .li { font-size: 42px; } .sk span { border-radius: 4px; }
      .li span { border-radius: 4px; font: 800 40px var(--font-body); }
      .list-title::before { content: "# "; }
      .stamp { font: 800 82px var(--font-body); border-radius: 4px; border-width: 6px; background: #030704; }
      .meter-label, .meter-days { font-family: var(--font-body); } .meter-track, .meter-fill { border-radius: 4px; }
      .note { font-size: 40px; }
      .sub span { font: 800 54px var(--font-body); border: 2px solid #1f5a31; border-radius: 6px; padding: 10px 26px; }
      #komur { left: 20px; margin-left: 0; width: 470px; bottom: -40px; }"""
)
