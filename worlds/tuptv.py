from worlds import Font, World

# Eski tüp televizyon: kalın ahşap çerçeve, tarama çizgileri, renk kayması, parazitle kanal değişimi.
WORLD = World(
    id="tuptv",
    name="Tüp TV",
    desc="eski tüp televizyon ekranı, tarama çizgileri, renk kayması, parazitle sahne geçişi (eskiden-şimdi, nostalji konuları)",
    fonts=(Font("VT323", "vt323"),),
    transition="static",
    head_chars=(16, 11),
    motion={
        "l1": '{scaleY: 0, duration: 0.25, ease: "steps(3)"}',
        "l2": '{scaleY: 0, scaleX: 1.3, duration: 0.3, ease: "steps(4)"}',
        "card": '{scaleX: 0, scaleY: 0.02, duration: 0.35, ease: "power3.out"}',
    },
    decor="""<div class="tv-scan"></div><div class="tv-frame"></div><div class="tv-knobs"><i></i><i></i></div>
      <div class="tv-ch">CH 03</div>""",
    accessory="""<line x1="168" y1="70" x2="96" y2="-70" stroke="#c9c9c9" stroke-width="8" stroke-linecap="round"/>
    <line x1="232" y1="70" x2="316" y2="-64" stroke="#c9c9c9" stroke-width="8" stroke-linecap="round"/>
    <circle cx="96" cy="-70" r="14" fill="#ff4d4d"/><circle cx="316" cy="-64" r="14" fill="#ff4d4d"/>
    <ellipse cx="200" cy="72" rx="46" ry="14" fill="#4a4a4a"/>""",
    css="""
      :root { --ground: #12161f; --ground-2: #24303f; --ink: #f2f6ff; --accent: #ffd23f; --muted: #a9b8d0;
        --card: #0b0f16dd; --card-ink: #f2f6ff; --good: #5dff8a; --bad: #ff5a5a; --line: #ffffff33; --soft: #2a3447;
        --muted-ink: #a9b8d0; --pill-1: #1f6b45; --pill-2: #2650a8; --pill-3: #9a3a28; --pill-ink: #fff;
        --on-ink: #08260f; --off: #2a3447; --off-ink: #6c7a92; --bubble: #2650a8; --bubble-ink: #fff;
        --paper: #0b0f16; --accent-ink: #12161f; --ok-ink: #5dff8a; --sub-bg: #000000dd; --sub-ink: #ffd23f;
        --radius: 14px;
        --fx: repeating-linear-gradient(0deg, #fff 0 3px, #333 3px 5px, #999 5px 9px, #111 9px 12px);
        --font-display: "VT323", monospace; --font-body: "VT323", monospace; }
      html, body { background: radial-gradient(ellipse 75% 60% at 50% 45%, var(--ground-2), var(--ground) 80%); }
      #fx { background: var(--fx); }
      .dots { background: radial-gradient(ellipse 80% 70% at 50% 50%, transparent 60%, #000000aa 100%); }
      .tv-scan { position: absolute; inset: 0; z-index: 12; pointer-events: none;
        background: repeating-linear-gradient(0deg, #00000038 0 2px, transparent 2px 5px); }
      .tv-frame { position: absolute; inset: 0; z-index: 13; pointer-events: none; border: 34px solid #4a2f1d;
        border-radius: 60px; box-shadow: inset 0 0 0 10px #2b1a10, inset 0 0 90px #000; }
      .tv-knobs { position: absolute; right: 54px; top: 610px; z-index: 14; display: flex; flex-direction: column; gap: 30px; }
      .tv-knobs i { width: 62px; height: 62px; border-radius: 31px; background: radial-gradient(#d9d9d9, #6b6b6b);
        border: 5px solid #2b1a10; }
      .tv-ch { position: absolute; top: 70px; right: 200px; z-index: 14; font: 400 64px var(--font-display);
        color: #5dff8a; text-shadow: 0 0 10px #5dff8a; }
      .head { top: 170px; line-height: 0.9; }
      .head span { text-shadow: 3px 0 0 #ff2d55aa, -3px 0 0 #00e5ffaa; }
      .l1 { font: 400 110px var(--font-display); color: var(--ink); letter-spacing: 4px; }
      .l2 { font: 400 160px var(--font-display); color: var(--accent); letter-spacing: 4px; }
      .card { top: 600px; border: 4px solid #f2f6ff55; box-shadow: 0 0 40px #9fd3ff33; }
      .meter-label { font: 400 66px var(--font-body); } .meter-days { font: 400 52px var(--font-body); }
      .models .row { font: 400 54px var(--font-body); }
      .m { font: 400 58px var(--font-display); border-radius: 6px; min-width: 210px; }
      .agent { font: 400 62px var(--font-body); border-radius: 8px; }
      .bubble { font: 400 62px var(--font-body); border-radius: 10px; }
      .ai { font: 400 58px var(--font-body); border-color: #ff5a5a; color: #ffd0d0; border-radius: 10px; }
      .arrow { font: 400 80px var(--font-body); }
      .doc { border-color: #f2f6ff; border-radius: 6px; } .doc b { font: 400 52px var(--font-body); }
      .sk, .li { font: 400 56px var(--font-body); } .sk span { border-radius: 4px; }
      .sk-note { font: 400 56px var(--font-body); }
      .stamp { font: 400 110px var(--font-display); background: #12161f; }
      .list-title { font: 400 48px var(--font-body); color: var(--accent); }
      .li span { font: 400 56px var(--font-display); border-radius: 6px; }
      .note { font: 400 60px var(--font-body); }
      .sub span { font: 400 72px var(--font-body); padding: 4px 26px; text-shadow: 2px 0 0 #ff2d5566, -2px 0 0 #00e5ff66; }
      #komur { width: 430px; margin-left: -215px; left: 46%; bottom: -10px; z-index: 9; }"""
)
