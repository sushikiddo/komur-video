from worlds import Font, World

# Mantar pano: raptiyeli kâğıtlar, yapışkan notlar, kırmızı ip; her şey iğneyle tutturulmuş gibi düşer.
WORLD = World(
    id="pano",
    name="Mantar pano",
    desc="mantar pano, raptiyeli kâğıtlar, yapışkan notlar, kırmızı ip (plan, yapılacaklar, ipucu panosu konuları)",
    fonts=(Font("Amatic SC", "amatic", "700"), Font("Kalam", "kalam", "700")),
    transition="zoom",
    head_chars=(27, 18),
    motion={
        "l1": '{y: -120, rotate: -10, opacity: 0, duration: 0.45, ease: "back.out(1.6)"}',
        "l2": '{y: -120, rotate: 8, opacity: 0, duration: 0.45, ease: "back.out(1.6)"}',
        "card": '{y: -200, rotate: -12, opacity: 0, duration: 0.5, ease: "back.out(1.4)"}',
    },
    decor="""<div class="yarn"></div><div class="pin-note">yapılacak</div>""",
    accessory="""<g transform="rotate(20 330 50)"><rect x="324" y="40" width="12" height="40" rx="3" fill="#c9c9c9"/>
    <circle cx="330" cy="36" r="24" fill="#d23b3b" stroke="#8a1f1f" stroke-width="5"/>
    <circle cx="322" cy="28" r="7" fill="#ff9a9a"/></g>""",
    css="""
      :root { --ground: #a87a4c; --ground-2: #c4956a; --ink: #2b2b2b; --accent: #d23b3b; --muted: #555;
        --card: #ffe873; --card-ink: #2b2b2b; --good: #3f9b4f; --bad: #d23b3b; --line: #00000033; --soft: #f0d65a;
        --muted-ink: #6a5a2a; --pill-1: #3f9b4f; --pill-2: #2d6fd2; --pill-3: #d23b3b; --pill-ink: #fff;
        --on-ink: #fff; --off: #e8d47a; --off-ink: #9a8a4a; --bubble: #fffdf5; --bubble-ink: #2b2b2b;
        --paper: #fffdf5; --accent-ink: #fff; --ok-ink: #2e7a3c; --sub-bg: #fffdf5; --sub-ink: #2b2b2b;
        --radius: 2px; --fx: #a87a4c;
        --font-display: "Amatic SC", cursive; --font-body: "Kalam", cursive; }
      html, body { background: radial-gradient(ellipse 90% 70% at 50% 45%, var(--ground-2), var(--ground) 85%); }
      .dots { background-image: radial-gradient(#6b4423aa 2px, transparent 3px), radial-gradient(#e0b88a99 1.5px, transparent 2.5px),
        radial-gradient(#5a3a1c66 3px, transparent 4px);
        background-size: 23px 19px, 31px 27px, 47px 41px; background-position: 0 0, 11px 7px, 5px 20px; }
      body::after { content: ""; position: absolute; inset: 0; border: 28px solid #6e4a2a; pointer-events: none;
        box-shadow: inset 0 0 0 6px #4e321b; }
      .yarn { position: absolute; left: 60px; top: 560px; width: 900px; height: 6px; background: #c22f2f;
        transform: rotate(-6deg); transform-origin: 0 50%; box-shadow: 0 3px 0 #0003; }
      .pin-note { position: absolute; right: 52px; top: 360px; width: 150px; padding: 20px 10px 14px; background: #9fe0f5;
        transform: rotate(8deg); font: 700 34px "Kalam", cursive; color: #1d4a5a; text-align: center; box-shadow: 4px 6px 0 #0003; }
      .pin-note::before, .head::before, .card::before, .sub span::before { content: ""; position: absolute; top: -14px; left: 50%;
        width: 30px; height: 30px; margin-left: -15px; border-radius: 50%; background: radial-gradient(circle at 35% 35%, #ff8a8a, #c22f2f 60%);
        box-shadow: 0 4px 0 #0004; }
      .head { left: 70px; right: 200px; top: 170px; background: #fffdf5; padding: 26px 30px 18px; transform: rotate(-2deg);
        box-shadow: 6px 10px 0 #0003; line-height: 0.95; }
      .head span { text-shadow: none; }
      .l1 { font: 700 92px var(--font-display); color: var(--ink); }
      .l2 { font: 700 136px var(--font-display); color: var(--accent); }
      .card { left: 80px; right: 182px; top: 650px; transform: rotate(1.5deg); box-shadow: 8px 12px 0 #0003; }
      .meter-label { font: 700 56px var(--font-body); } .meter-days { font: 700 44px var(--font-body); }
      .meter-track { border: 3px solid #2b2b2b; }
      .models .row { font: 700 44px var(--font-body); } .models .row + .row { border-top: 3px dashed var(--line); }
      .m { font: 700 58px var(--font-display); border-radius: 4px; }
      .agent { font: 700 50px var(--font-body); border: 3px solid #2b2b2b; border-radius: 4px; }
      .bubble { font: 700 48px var(--font-body); border: 3px solid #2b2b2b; border-radius: 4px; transform: rotate(-1deg); }
      .ai { font: 700 44px var(--font-body); border: 3px solid #d23b3b; color: #b02a2a; border-radius: 4px; }
      .doc { border: 3px solid #2b2b2b; border-radius: 2px; transform: rotate(-2deg); } .doc b { font: 700 42px var(--font-body); }
      .sk, .li { font: 700 44px var(--font-body); } .sk span { border-radius: 4px; background: #d23b3b; color: #fff; }
      .sk-note { font: 700 58px var(--font-display); }
      .stamp { font: 700 96px var(--font-display); background: #ffe873; }
      .list-title { font: 700 56px var(--font-display); letter-spacing: 1px; }
      .li span { background: #d23b3b; color: #fff; font: 700 44px var(--font-display); }
      .list { gap: 16px; }
      .note { font: 700 64px var(--font-display); }
      .sub span { position: relative; font: 700 56px var(--font-body); border-radius: 2px; box-shadow: 5px 7px 0 #0003; padding: 14px 30px 8px; }
      #komur { left: 40px; margin-left: 0; width: 450px; bottom: -10px; }"""
)
