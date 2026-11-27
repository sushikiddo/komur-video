from worlds import Font, World

# Çizgi roman sayfası: sarı nokta baskı zemin, kalın siyah çerçeveli kareler, konuşma balonları, "POW!".
WORLD = World(
    id="cizgiroman",
    name="Çizgi roman",
    desc="çizgi roman sayfası, nokta baskı zemin, kalın siyah çerçeveli kareler, konuşma balonları (süper güç, hile, şaşırtıcı ipucu konuları)",
    fonts=(Font("Bangers", "bangers"), Font("Patrick Hand", "patrickhand")),
    transition="iris",
    head_chars=(18, 13),
    motion={
        "l1": '{scale: 0, rotate: -20, duration: 0.35, ease: "back.out(3)"}',
        "l2": '{scale: 0, rotate: 15, duration: 0.4, ease: "back.out(3)"}',
        "card": '{scale: 0.3, rotate: 8, opacity: 0, duration: 0.4, ease: "back.out(2)"}',
    },
    decor="""<div class="burst">POW!</div>""",
    accessory="""<path fill-rule="evenodd" fill="#e8202a" stroke="#111" stroke-width="7"
      d="M60 200 Q70 160 140 162 Q200 170 260 162 Q330 160 340 200 Q350 250 300 262 Q240 270 200 246 Q160 270 100 262 Q50 250 60 200 Z
         M140 180 A40 38 0 1 0 140.1 180 Z M260 180 A40 38 0 1 0 260.1 180 Z"/>
    <path d="M58 206 L14 186 M58 214 L18 232" stroke="#e8202a" stroke-width="10" stroke-linecap="round"/>""",
    css="""
      :root { --ground: #ffd400; --ground-2: #ffe866; --ink: #ffffff; --accent: #e8202a; --muted: #111;
        --card: #ffffff; --card-ink: #111111; --good: #1fa64a; --bad: #e8202a; --line: #111; --soft: #ffe866;
        --muted-ink: #333; --pill-1: #1fa64a; --pill-2: #1e5ee8; --pill-3: #e8202a; --pill-ink: #fff;
        --on-ink: #fff; --off: #bdbdbd; --off-ink: #555; --bubble: #fff; --bubble-ink: #111;
        --paper: #fff; --accent-ink: #111; --ok-ink: #1fa64a; --sub-bg: #fff6c2; --sub-ink: #111;
        --radius: 4px; --fx: #111;
        --font-display: "Bangers", cursive; --font-body: "Patrick Hand", cursive; }
      html, body { background: radial-gradient(ellipse 90% 70% at 50% 40%, var(--ground-2), var(--ground) 80%); }
      .dots { background-image: radial-gradient(#e0a80099 7px, transparent 7.5px); background-size: 34px 34px; }
      .burst { position: absolute; right: 24px; top: 470px; width: 200px; height: 200px; transform: rotate(14deg);
        background: #e8202a; color: #fff; font: 400 62px var(--font-display); display: flex; align-items: center;
        justify-content: center; -webkit-text-stroke: 3px #111;
        clip-path: polygon(50% 0, 61% 30%, 95% 18%, 72% 45%, 100% 62%, 68% 66%, 78% 100%, 50% 75%, 22% 100%, 32% 66%, 0 62%, 28% 45%, 5% 18%, 39% 30%); }
      .head { top: 170px; transform: rotate(-3deg); line-height: 0.95; letter-spacing: 3px; }
      .head span { text-shadow: 7px 7px 0 #111; -webkit-text-stroke: 4px #111; paint-order: stroke fill; }
      .l1 { font: 400 112px var(--font-display); color: #fff; }
      .l2 { font: 400 156px var(--font-display); color: var(--accent); }
      .card { left: 72px; right: 176px; top: 630px; border: 8px solid #111; box-shadow: 14px 14px 0 #111; transform: rotate(-1.5deg); }
      .meter-label { font: 400 64px var(--font-display); letter-spacing: 2px; } .meter-days { font: 400 46px var(--font-body); }
      .meter-track { border: 5px solid #111; }
      .models .row { font: 400 46px var(--font-body); } .models .row + .row { border-top: 4px solid #111; }
      .m { font: 400 56px var(--font-display); border: 4px solid #111; letter-spacing: 2px; }
      .agent { font: 400 60px var(--font-display); border: 5px solid #111; letter-spacing: 2px; }
      .bubble { font: 400 52px var(--font-body); border: 5px solid #111; border-radius: 50px 50px 8px 50px; }
      .ai { font: 400 48px var(--font-body); border: 5px solid #111; border-radius: 50px 50px 50px 8px; }
      .arrow { font: 400 80px var(--font-display); }
      .doc { border: 5px solid #111; border-radius: 4px; transform: rotate(2deg); } .doc b { font: 400 46px var(--font-body); }
      .sk, .li { font: 400 48px var(--font-body); } .sk span { border: 3px solid #111; }
      .sk-note { font: 400 56px var(--font-display); letter-spacing: 2px; }
      .stamp { font: 400 100px var(--font-display); background: #fff; border-width: 8px; letter-spacing: 4px; }
      .list-title { font: 400 50px var(--font-display); color: var(--accent); letter-spacing: 3px; }
      .li span { border: 4px solid #111; font: 400 48px var(--font-display); }
      .note { font: 400 60px var(--font-display); letter-spacing: 2px; }
      .sub span { font: 400 58px var(--font-body); border: 5px solid #111; border-radius: 4px; box-shadow: 8px 8px 0 #111; }
      #komur { left: 30px; margin-left: 0; width: 460px; bottom: -40px; }"""
)
