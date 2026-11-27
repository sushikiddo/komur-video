from worlds import Font, World

# 8-bit gece oyun ekranı: piksel yazı, kalın piksel çerçeveler, can barı ve blok zemin.
WORLD = World(
    id="piksel",
    name="Piksel",
    desc="8-bit oyun ekranı, piksel yazılar, can barı ve blok zemin (seviye atlama, oyunlaştırma, adım adım ilerleme konuları)",
    fonts=(Font("Jersey 10", "jersey10"), Font("VT323", "vt323")),
    transition="iris",
    head_chars=(20, 13),
    motion={
        "l1": '{y: -60, opacity: 0, duration: 0.4, ease: "steps(4)"}',
        "l2": '{scale: 0, duration: 0.4, ease: "steps(5)"}',
        "card": '{scale: 0, duration: 0.35, ease: "steps(6)"}',
    },
    decor="""<div class="px-hud"><span>KÖMÜR</span><b><i></i><i></i><i></i></b><span>SKOR 000120</span></div>
      <div class="px-ground"></div>""",
    accessory="""<g transform="translate(0 -28)"><polygon fill="#ffd84a" stroke="#7a5a00" stroke-width="6"
      points="120,90 120,30 150,30 150,60 180,60 180,20 220,20 220,60 250,60 250,30 280,30 280,90"/>
    <rect x="190" y="70" width="20" height="14" fill="#ff4d6d"/></g>""",
    css="""
      :root { --ground: #0f0e2a; --ground-2: #232057; --ink: #ffffff; --accent: #ffd84a; --muted: #b8b4ff;
        --card: #24204d; --card-ink: #ffffff; --good: #5dfc8d; --bad: #ff4d6d; --line: #ffffff44; --soft: #3a3576;
        --muted-ink: #b8b4ff; --pill-1: #1f8a4a; --pill-2: #2f5fd0; --pill-3: #c4314f; --pill-ink: #fff;
        --on-ink: #0b2a15; --off: #3a3576; --off-ink: #8a86c9; --bubble: #2f5fd0; --bubble-ink: #fff;
        --paper: #161340; --accent-ink: #0f0e2a; --ok-ink: #5dfc8d; --sub-bg: #000; --sub-ink: #fff;
        --radius: 0px; --fx: #000;
        --font-display: "Jersey 10", sans-serif; --font-body: "VT323", monospace; }
      html, body { background: linear-gradient(180deg, var(--ground) 0%, var(--ground-2) 100%); }
      .dots { background: conic-gradient(from 0deg at 6px 6px, transparent 75%, #ffffff99 0) 0 0 / 150px 170px,
        conic-gradient(from 0deg at 4px 4px, transparent 75%, #ffffff66 0) 60px 80px / 110px 130px; }
      .px-hud { position: absolute; top: 56px; left: 40px; right: 40px; display: flex; justify-content: space-between;
        align-items: center; font: 400 48px var(--font-display); color: #fff; }
      .px-hud b { display: flex; gap: 10px; }
      .px-hud i { width: 34px; height: 30px; background: #ff4d6d;
        clip-path: polygon(0 20%, 20% 0, 40% 0, 50% 20%, 60% 0, 80% 0, 100% 20%, 100% 50%, 50% 100%, 0 50%); }
      .px-ground { position: absolute; left: 0; right: 0; bottom: 0; height: 120px; border-top: 8px solid #5dfc8d;
        background: repeating-linear-gradient(90deg, #6b3f1f 0 60px, #5a3418 60px 64px), #6b3f1f; }
      .head { top: 190px; line-height: 1.9; }
      .head span { text-shadow: 6px 6px 0 #000; }
      .l1 { font: 400 100px var(--font-display); color: var(--muted); }
      .l2 { font: 400 150px var(--font-display); color: var(--accent); }
      .head span { line-height: 0.95; letter-spacing: 3px; }
      .card { top: 600px; border: 6px solid #fff; box-shadow: 0 0 0 6px #000, 14px 14px 0 6px #000; }
      .meter-label { font: 400 64px var(--font-body); } .meter-days { font: 400 52px var(--font-body); }
      .meter-track { border: 4px solid #fff; } .meter-fill, .meter-track { border-radius: 0; }
      .models .row { font: 400 54px var(--font-body); } .models .row + .row { border-top: 4px dotted var(--line); }
      .m { font: 400 52px var(--font-display); border-radius: 0; min-width: 210px; padding: 16px 18px; box-shadow: 4px 4px 0 #000; }
      .agent { font: 400 64px var(--font-body); border-radius: 0; box-shadow: 6px 6px 0 #000; }
      .bubble { font: 400 60px var(--font-body); border-radius: 0; box-shadow: 6px 6px 0 #000; }
      .ai { font: 400 56px var(--font-body); border-radius: 0; border: 4px solid #ff4d6d; color: #ffd0d8; }
      .arrow { color: #ffd84a; } .doc { border-radius: 0; border: 4px solid #fff; } .doc b { font: 400 54px var(--font-body); }
      .doc i { border-radius: 0; }
      .sk, .li { font: 400 56px var(--font-body); } .sk span { border-radius: 0; }
      .sk-note { font: 400 54px var(--font-display); }
      .stamp { font: 400 100px var(--font-display); border-radius: 0; background: #0f0e2a; padding: 0 24px; }
      .list-title { font: 400 48px var(--font-display); letter-spacing: 2px; }
      .li span { border-radius: 0; font: 400 50px var(--font-display); box-shadow: 4px 4px 0 #000; }
      .note { font: 400 58px var(--font-display); }
      .sub span { font: 400 68px var(--font-body); border: 5px solid #fff; border-radius: 0; }
      #komur { left: 40px; margin-left: 0; width: 440px; bottom: 60px; }"""
)
