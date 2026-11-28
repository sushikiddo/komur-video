from worlds import Font, World

# Temiz laboratuvar: beyaz zemin, ince ölçü ızgarası, camgöbeği vurgular, deney etiketi gibi başlık.
WORLD = World(
    id="laboratuvar",
    name="Laboratuvar",
    desc="temiz beyaz laboratuvar, ölçü ızgarası, cam tüpler, deney etiketleri (deney, test, karşılaştırma, ölçüm konuları)",
    fonts=(Font("IBM Plex Sans", "plexsans", "700"), Font("IBM Plex Mono", "plexmono", "600")),
    transition="wipe",
    head_chars=(24, 11),
    motion={
        "l1": '{opacity: 0, x: -40, duration: 0.35, ease: "power2.out"}',
        "l2": '{opacity: 0, y: 30, duration: 0.4, ease: "power3.out"}',
        "card": '{opacity: 0, scale: 0.96, y: 30, duration: 0.4, ease: "power3.out"}',
    },
    decor="""<div class="lab-scale"></div><div class="lab-tube t1"><i></i></div><div class="lab-tube t2"><i></i></div>
      <div class="lab-tag">DENEY NO 01</div>""",
    accessory="""<path d="M36 214 Q36 150 200 150 Q364 150 364 214" stroke="#0b2540" stroke-width="14" fill="none"/>
    <rect x="84" y="170" width="112" height="92" rx="34" fill="#bfefff66" stroke="#00a6c8" stroke-width="9"/>
    <rect x="204" y="170" width="112" height="92" rx="34" fill="#bfefff66" stroke="#00a6c8" stroke-width="9"/>
    <rect x="192" y="200" width="16" height="12" fill="#00a6c8"/>""",
    css="""
      :root { --ground: #eef4f8; --ground-2: #ffffff; --ink: #0b2540; --accent: #00809c; --muted: #4a6a82;
        --card: #ffffff; --card-ink: #0b2540; --good: #19b37a; --bad: #e5484d; --line: #c9dbe6; --soft: #e3edf3;
        --muted-ink: #5b7a90; --pill-1: #19b37a; --pill-2: #0a7fbf; --pill-3: #e5484d; --pill-ink: #fff;
        --on-ink: #fff; --off: #e3edf3; --off-ink: #9ab0c0; --bubble: #0b2540; --bubble-ink: #fff;
        --paper: #f7fbfd; --accent-ink: #fff; --ok-ink: #128a5e; --sub-bg: #ffffff; --sub-ink: #0b2540;
        --radius: 20px; --fx: #00a6c8;
        --font-display: "IBM Plex Sans", sans-serif; --font-body: "IBM Plex Mono", monospace; }
      html, body { background: radial-gradient(ellipse 90% 70% at 50% 40%, var(--ground-2), var(--ground) 80%); }
      .dots { background-image: linear-gradient(#0b25400c 2px, transparent 2px), linear-gradient(90deg, #0b25400c 2px, transparent 2px);
        background-size: 60px 60px; }
      .lab-scale { position: absolute; left: 22px; top: 560px; height: 720px; width: 26px; border-left: 4px solid #0b254055;
        background: repeating-linear-gradient(180deg, #0b254055 0 3px, transparent 3px 30px); background-size: 16px 100%;
        background-repeat: no-repeat; }
      .lab-tube { position: absolute; bottom: 120px; width: 70px; height: 300px; border: 6px solid #9fc4d6; border-top: 0;
        border-radius: 0 0 35px 35px; overflow: hidden; background: #ffffff88; }
      .lab-tube i { position: absolute; left: 0; right: 0; bottom: 0; height: 55%; background: #00a6c8aa; }
      .lab-tube.t1 { right: 190px; } .lab-tube.t2 { right: 90px; height: 220px; }
      .lab-tube.t2 i { background: #e5484daa; height: 40%; }
      .lab-tag { position: absolute; top: 60px; right: 40px; font: 600 30px var(--font-body); color: #fff; background: #0b2540;
        padding: 10px 20px; border-radius: 8px; }
      #root.story-film .lab-tag { display: none; }
      .head { top: 190px; text-align: left; line-height: 1.05; text-transform: none; }
      .head span { text-shadow: none; }
      .l1 { font: 600 48px var(--font-body); color: var(--accent); text-transform: uppercase; letter-spacing: 4px; }
      .l1::before { content: "● "; }
      .l2 { font: 700 118px var(--font-display); color: var(--ink); text-transform: uppercase; letter-spacing: -1px; }
      .card { top: 630px; border: 2px solid var(--line); border-top: 12px solid var(--accent); box-shadow: 0 20px 50px #0b254022; }
      .meter-label { font: 700 52px var(--font-display); } .meter-days { font: 600 38px var(--font-body); }
      .models .row { font: 600 38px var(--font-body); }
      .m { font: 700 42px var(--font-display); border-radius: 12px; min-width: 210px; }
      .agent { font: 700 46px var(--font-display); border-radius: 16px; }
      .bubble { font: 600 42px var(--font-body); border-radius: 18px 18px 4px 18px; }
      .ai { font: 600 40px var(--font-body); border: 3px solid #e5484d; color: #c22f35; border-radius: 18px; }
      .doc { width: 580px; border: 2px solid var(--line); border-radius: 12px; } .doc b { font: 600 38px var(--font-body); }
      .sk, .li { font: 600 40px var(--font-body); } .sk span { background: #00809c; border-radius: 8px; }
      .sk-note { font: 700 44px var(--font-display); }
      .stamp { font: 700 84px var(--font-display); background: #fff; border-radius: 12px; }
      .list-title { font: 600 34px var(--font-body); letter-spacing: 4px; }
      .li span { background: #0b2540; font: 700 40px var(--font-display); border-radius: 12px; }
      .note { font: 700 48px var(--font-display); }
      .sub span { font: 700 58px var(--font-display); border-radius: 8px; border-left: 12px solid #00a6c8;
        box-shadow: 0 10px 30px #0b254022; }
      #komur { left: 60px; margin-left: 0; width: 450px; bottom: -40px; }"""
)
