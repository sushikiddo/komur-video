from worlds import Font, World

# Kâğıt kesik ve kraft: üst üste katmanlı renkli kâğıtlar, bantla yapıştırılmış kesik kartlar.
WORLD = World(
    id="kraft",
    name="Kâğıt kesik",
    desc="kraft kâğıt, üst üste katmanlı renkli kâğıt kesikler, bantla yapıştırılmış kartlar (el yapımı, yaratıcı, başlangıç konuları)",
    fonts=(Font("Grandstander", "grandstander", "400 900"), Font("Nunito", "nunito", "400 900")),
    transition="page",
    head_chars=(20, 12),
    motion={
        "l1": '{scale: 0.5, rotate: -8, opacity: 0, duration: 0.4, ease: "back.out(2)"}',
        "l2": '{scale: 0.5, rotate: 6, opacity: 0, duration: 0.45, ease: "back.out(2)"}',
        "card": '{y: 60, rotate: 4, opacity: 0, duration: 0.45, ease: "back.out(1.7)"}',
    },
    decor="""<div class="kr-layer a"></div><div class="kr-layer b"></div><div class="kr-layer c"></div>""",
    accessory="""<rect x="30" y="100" width="110" height="34" fill="#f1e3c3cc" transform="rotate(-50 85 117)"/>
    <rect x="240" y="300" width="90" height="28" fill="#f1e3c3cc" transform="rotate(24 285 314)"/>""",
    css="""
      :root { --ground: #c9a27a; --ground-2: #d8b48c; --ink: #fdf6e3; --accent: #264653; --muted: #fdf6e3;
        --card: #fdf6e3; --card-ink: #264653; --good: #2a9d8f; --bad: #e76f51; --line: #26465333; --soft: #ecdcbc;
        --muted-ink: #6b5a3e; --pill-1: #2a9d8f; --pill-2: #457b9d; --pill-3: #e76f51; --pill-ink: #fff;
        --on-ink: #fff; --off: #ecdcbc; --off-ink: #a8946e; --bubble: #e9c46a; --bubble-ink: #264653;
        --paper: #fff; --accent-ink: #fff; --ok-ink: #1f7a6f; --sub-bg: #2a9d8f; --sub-ink: #fff;
        --radius: 6px; --fx: #e9c46a;
        --font-display: "Grandstander", cursive; --font-body: "Nunito", sans-serif; }
      html, body { background: var(--ground); }
      .dots { background-image: radial-gradient(#8a6a4433 1px, transparent 2px), radial-gradient(#fff3 1px, transparent 2px);
        background-size: 7px 9px, 11px 13px; }
      .kr-layer { position: absolute; left: -10%; right: -10%; filter: drop-shadow(0 -8px 0 #0002); }
      .kr-layer.a { bottom: 0; height: 640px; background: #e9c46a;
        clip-path: polygon(0 18%, 12% 10%, 26% 20%, 40% 8%, 55% 18%, 70% 6%, 84% 16%, 100% 8%, 100% 100%, 0 100%); }
      .kr-layer.b { bottom: 0; height: 470px; background: #f4a261;
        clip-path: polygon(0 12%, 15% 22%, 30% 8%, 46% 20%, 60% 10%, 76% 24%, 90% 12%, 100% 20%, 100% 100%, 0 100%); }
      .kr-layer.c { bottom: 0; height: 280px; background: #2a9d8f;
        clip-path: polygon(0 20%, 18% 6%, 34% 22%, 50% 10%, 66% 26%, 82% 8%, 100% 18%, 100% 100%, 0 100%); }
      .head { top: 170px; line-height: 1; }
      .head span { text-shadow: none; }
      .l1 { font: 800 76px var(--font-display); color: #264653; background: #fdf6e3; display: inline-block !important;
        padding: 6px 26px; transform: rotate(-2deg); box-shadow: 0 8px 0 #0002; }
      .l2 { font: 900 128px var(--font-display); color: #264653; margin-top: 18px;
        text-shadow: 6px 6px 0 #fdf6e3, 9px 11px 0 #0002; }
      .card { top: 650px; box-shadow: 0 12px 0 #0002; padding-bottom: 56px;
        clip-path: polygon(0 0, 100% 0, 100% 94%, 92% 97%, 82% 94%, 70% 98%, 58% 95%, 46% 99%, 34% 95%, 22% 98%, 10% 94%, 0 97%); }
      .card.lie { clip-path: none; }  /* UYDURMA mührü kartın altına taşar, kesilmesin */
      .meter-label { font: 900 54px var(--font-display); } .meter-days { font: 800 42px var(--font-body); }
      .models .row { font: 700 44px var(--font-body); } .models .row + .row { border-top: 3px dashed var(--line); }
      .m { font: 800 46px var(--font-display); border-radius: 10px; transform: rotate(-2deg); }
      .agent { font: 900 50px var(--font-display); border-radius: 12px; }
      .bubble { font: 800 48px var(--font-body); border-radius: 30px 30px 6px 30px; }
      .ai { font: 800 44px var(--font-body); border: 4px solid #e76f51; color: #c4502f; }
      .doc { border: 4px solid #264653; transform: rotate(-2deg); } .doc b { font: 800 42px var(--font-display); }
      .sk, .li { font: 700 46px var(--font-body); } .sk span { background: #e76f51; }
      .sk-note { font: 800 48px var(--font-display); }
      .stamp { font: 900 90px var(--font-display); background: #fdf6e3; }
      .list-title { font: 800 38px var(--font-body); letter-spacing: 4px; }
      .li span { background: #2a9d8f; font: 900 44px var(--font-display); }
      .note { font: 800 52px var(--font-display); }
      .sub span { font: 800 58px var(--font-body); border-radius: 4px; transform: rotate(-1deg); box-shadow: 0 6px 0 #0003; }
      #komur { left: auto; right: 10px; margin-left: 0; width: 460px; bottom: -30px; }"""
)
