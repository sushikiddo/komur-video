from worlds import Font, World

# Karanlık arcade salonu: pembe ve camgöbeği neon tüpler, parlayan çerçeveler, titreyerek yanan yazılar.
WORLD = World(
    id="neon",
    name="Neon",
    desc="karanlık arcade salonu, pembe ve camgöbeği neon tüpler, titreyerek yanan yazılar (hız, heyecan, yeni özellik konuları)",
    fonts=(Font("Monoton", "monoton"), Font("Rajdhani", "rajdhani", "700")),
    transition="flash",
    head_chars=(13, 12),
    motion={
        "l1": '{opacity: 0, duration: 0.5, ease: "steps(5)"}',
        "l2": '{opacity: 0, scale: 1.15, duration: 0.45, ease: "steps(4)"}',
        "card": '{opacity: 0, scale: 0.9, duration: 0.35, ease: "steps(5)"}',
    },
    decor="""<div class="neon-frame"></div><div class="neon-floor"></div>""",
    accessory="""<rect x="80" y="172" width="118" height="86" rx="30" fill="#00f0ff33" stroke="#00f0ff" stroke-width="9"/>
    <rect x="202" y="172" width="118" height="86" rx="30" fill="#ff3df233" stroke="#ff3df2" stroke-width="9"/>
    <path d="M198 206 Q200 196 202 206" stroke="#fff" stroke-width="8" fill="none"/>
    <line x1="80" y1="200" x2="40" y2="186" stroke="#00f0ff" stroke-width="8" stroke-linecap="round"/>
    <line x1="320" y1="200" x2="360" y2="186" stroke="#ff3df2" stroke-width="8" stroke-linecap="round"/>""",
    css="""
      :root { --ground: #07020f; --ground-2: #2a0838; --ink: #ffffff; --accent: #00f0ff; --muted: #c9a7ff;
        --card: #0d0620e6; --card-ink: #f4ecff; --good: #39ff88; --bad: #ff3d6e; --line: #ff3df255; --soft: #2a1a44;
        --muted-ink: #c9a7ff; --pill-1: #0b3b2a; --pill-2: #08304a; --pill-3: #4a0c2c; --pill-ink: #fff;
        --on-ink: #062012; --off: #1c1430; --off-ink: #6b5a8a; --bubble: #2b0a3d; --bubble-ink: #fff;
        --paper: #120a24; --accent-ink: #07020f; --ok-ink: #39ff88; --sub-bg: #07020fcc; --sub-ink: #fff;
        --radius: 26px; --fx: #ff3df2;
        --font-display: "Monoton", cursive; --font-body: "Rajdhani", sans-serif; }
      html, body { background: radial-gradient(ellipse 90% 55% at 50% 40%, var(--ground-2), var(--ground) 70%); }
      .dots { background-image: radial-gradient(#ff3df21c 2px, transparent 2px); background-size: 40px 40px; }
      .neon-frame { position: absolute; inset: 40px 40px 40px 40px; border: 6px solid #ff3df2; border-radius: 48px;
        box-shadow: 0 0 24px #ff3df2, inset 0 0 24px #ff3df2aa; opacity: 0.75; }
      .neon-floor { position: absolute; left: 0; right: 0; bottom: 0; height: 420px;
        background: linear-gradient(180deg, transparent, #00f0ff22); }
      .head { top: 180px; }
      .head span { text-shadow: 0 0 10px currentColor, 0 0 34px currentColor; }
      .l1 { font: 400 86px var(--font-display); color: #ff3df2; letter-spacing: 2px; }
      .l2 { font: 700 132px var(--font-body); color: var(--accent); letter-spacing: 4px; }
      .card { top: 610px; border: 5px solid #00f0ff; box-shadow: 0 0 26px #00f0ffaa, inset 0 0 26px #00f0ff44; }
      .meter-label { font: 700 56px var(--font-body); } .meter-days { font: 700 44px var(--font-body); }
      .meter-fill { box-shadow: 0 0 20px var(--good); }
      .models .row { font: 700 46px var(--font-body); }
      .m { font: 700 52px var(--font-body); border: 3px solid currentColor; box-shadow: 0 0 14px #fff6; letter-spacing: 2px; }
      .haiku { color: #39ff88; } .sonnet { color: #00f0ff; } .opus { color: #ff3df2; }
      .agent { font: 700 54px var(--font-body); }
      .agent.on { box-shadow: 0 0 22px var(--good); }
      .bubble { font: 700 54px var(--font-body); border: 3px solid #ff3df2; box-shadow: 0 0 16px #ff3df2aa; }
      .ai { font: 700 50px var(--font-body); border: 3px solid #ff3d6e; color: #ffd0dc; }
      .arrow { color: #00f0ff; text-shadow: 0 0 14px #00f0ff; }
      .doc { border: 3px solid #00f0ff; } .doc b { font: 700 46px var(--font-body); }
      .sk { font: 700 50px var(--font-body); } .li { font: 700 45px var(--font-body); } .sk span { box-shadow: 0 0 14px #00f0ff; }
      .sk-note { font: 700 50px var(--font-body); text-shadow: 0 0 14px #39ff88; }
      .stamp { font: 400 80px var(--font-display); background: #07020f; box-shadow: 0 0 24px #ff3d6e; }
      .list-title { font: 700 42px var(--font-body); color: #ff3df2; }
      .li span { font: 700 46px var(--font-body); box-shadow: 0 0 14px #00f0ff; }
      .note { font: 700 54px var(--font-body); text-shadow: 0 0 12px currentColor; }
      .sub span { font: 700 66px var(--font-body); border: 3px solid #ff3df2; box-shadow: 0 0 18px #ff3df2aa;
        letter-spacing: 1px; }
      #komur { width: 500px; margin-left: -250px; left: 46%; }"""
)
