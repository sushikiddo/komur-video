from worlds import Font, World

# Antik papirüs ve taş tablet: lifli parşömen zemin, oyma harfler, ağır ve ağırbaşlı girişler.
WORLD = World(
    id="papirus",
    name="Papirüs",
    desc="antik papirüs ve taş tablet, oyma harfler, ağırbaşlı yavaş girişler (temel kural, eski bilgi, tarihçe konuları)",
    fonts=(Font("Cinzel", "cinzel", "400 900"), Font("Cormorant Garamond", "cormorant", "400 700")),
    transition="flash",
    head_chars=(15, 10),
    motion={
        "l1": '{opacity: 0, y: -30, duration: 0.6, ease: "power1.out"}',
        "l2": '{opacity: 0, scale: 1.2, duration: 0.6, ease: "power2.out"}',
        "card": '{opacity: 0, y: 50, duration: 0.6, ease: "power2.out"}',
    },
    decor="""<div class="frieze top"></div><div class="frieze bottom"></div>""",
    accessory="""<g fill="#6b8e23" stroke="#3f5a12" stroke-width="3">
      <ellipse cx="92" cy="150" rx="14" ry="26" transform="rotate(-50 92 150)"/><ellipse cx="108" cy="118" rx="14" ry="26" transform="rotate(-35 108 118)"/>
      <ellipse cx="130" cy="92" rx="14" ry="26" transform="rotate(-20 130 92)"/><ellipse cx="158" cy="74" rx="13" ry="24" transform="rotate(-8 158 74)"/>
      <ellipse cx="308" cy="150" rx="14" ry="26" transform="rotate(50 308 150)"/><ellipse cx="292" cy="118" rx="14" ry="26" transform="rotate(35 292 118)"/>
      <ellipse cx="270" cy="92" rx="14" ry="26" transform="rotate(20 270 92)"/><ellipse cx="242" cy="74" rx="13" ry="24" transform="rotate(8 242 74)"/></g>""",
    css="""
      :root { --ground: #d9c08a; --ground-2: #efdcb0; --ink: #3e2610; --accent: #8a2b0e; --muted: #6b4a22;
        --card: #d6c49a; --card-ink: #3e2610; --good: #5a7a2a; --bad: #8a2b0e; --line: #7a5a2e66; --soft: #c2ad80;
        --muted-ink: #6b4a22; --pill-1: #5a7a2a; --pill-2: #2f5a7a; --pill-3: #8a2b0e; --pill-ink: #f6ead0;
        --on-ink: #f6ead0; --off: #c2ad80; --off-ink: #8a7650; --bubble: #f3e6c4; --bubble-ink: #3e2610;
        --paper: #f3e6c4; --accent-ink: #f6ead0; --ok-ink: #4a6a1e; --sub-bg: #f3e6c4; --sub-ink: #3e2610;
        --radius: 10px; --fx: #f3e6c4;
        --font-display: "Cinzel", serif; --font-body: "Cormorant Garamond", serif; }
      html, body { background: radial-gradient(ellipse 85% 70% at 50% 45%, var(--ground-2), var(--ground) 85%); }
      .dots { background-image: repeating-linear-gradient(0deg, #7a5a2e14 0 3px, transparent 3px 9px),
        repeating-linear-gradient(90deg, #7a5a2e10 0 2px, transparent 2px 13px); }
      .frieze { position: absolute; left: 0; right: 0; height: 46px; background:
        repeating-linear-gradient(90deg, #7a5a2e 0 24px, transparent 24px 30px, #7a5a2e 30px 36px, transparent 36px 60px);
        border-top: 6px solid #7a5a2e; border-bottom: 6px solid #7a5a2e; opacity: 0.8; }
      .frieze.top { top: 50px; } .frieze.bottom { bottom: 40px; }
      .head { top: 170px; line-height: 1.1; }
      .head span { text-shadow: 0 2px 0 #fff6, 0 -2px 0 #0002; }
      .l1 { font: 700 70px var(--font-display); color: var(--muted); letter-spacing: 8px; }
      .l2 { font: 900 112px var(--font-display); color: var(--accent); letter-spacing: 2px; }
      .l2::after { content: ""; display: block; height: 0; width: 60%; margin: 16px auto 0; border-top: 6px double #7a5a2e; }
      .card { top: 650px; border: 6px solid #7a5a2e; background: linear-gradient(160deg, #e2d1a8, #c9b585);
        box-shadow: inset 0 0 40px #7a5a2e55, 0 14px 0 #7a5a2e55; }
      .meter-label { font: 700 52px var(--font-display); } .meter-days { font: 700 46px var(--font-body); }
      .meter-track { border: 3px solid #7a5a2e; }
      .models .row { font: 700 48px var(--font-body); } .models .row + .row { border-top: 3px solid var(--line); }
      .m { font: 700 40px var(--font-display); border-radius: 6px; min-width: 220px; }
      .agent { font: 700 44px var(--font-display); border: 3px solid #7a5a2e; }
      .bubble { font: italic 700 52px var(--font-body); border: 3px solid #7a5a2e; }
      .ai { font: italic 700 48px var(--font-body); border: 3px solid #8a2b0e; color: #8a2b0e; }
      .doc { border: 3px solid #7a5a2e; } .doc b { font: 700 44px var(--font-body); }
      .sk, .li { font: 700 50px var(--font-body); } .sk span { border-radius: 6px; background: #8a2b0e; }
      .sk-note { font: 700 42px var(--font-display); }
      .stamp { font: 900 76px var(--font-display); background: #d6c49a; }
      .list-title { font: 700 38px var(--font-display); letter-spacing: 6px; }
      .li span { background: #7a5a2e; color: #f6ead0; font: 700 40px var(--font-display); border-radius: 50%; }
      .note { font: 700 46px var(--font-display); }
      .sub span { font: 700 64px var(--font-body); border: 3px solid #7a5a2e; }
      #komur { width: 460px; margin-left: -230px; left: 46%; bottom: 0; }"""
)
