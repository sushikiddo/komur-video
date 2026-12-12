"""Dedicated high-CTR vertical cover (thumbnail) generator for Kömür videos.

Renders an uncluttered, subtitle-free 1080x1920 poster using the video's active
world palette, strongest visual asset, bold display title, and expressive Kömür
mascot. Falls back gracefully to a video frame if rendering is unavailable.
"""
from __future__ import annotations

import html as html_lib
from pathlib import Path
import shutil
import tempfile

import blocking
import build
import delivery
import supporting
import worlds


def _cover_lines(cfg: dict) -> tuple[str, str]:
    scenes = cfg.get("scenes") or []
    first = scenes[0] if scenes and isinstance(scenes[0], dict) else {}
    head = first.get("head")
    if isinstance(head, list) and len(head) == 2 and all(isinstance(x, str) and x.strip() for x in head):
        return head[0].strip().upper(), head[1].strip().upper()
    title = str((cfg.get("post") or {}).get("title") or cfg.get("title") or "KÖMÜR").strip().upper()
    words = title.split()
    mid = max(1, len(words) // 2)
    return " ".join(words[:mid])[:36], " ".join(words[mid:])[:36] or "DETAYLAR"


def _hero_visual(cfg: dict) -> dict | None:
    for scene in cfg.get("scenes") or []:
        if not isinstance(scene, dict):
            continue
        sup = scene.get("support")
        if isinstance(sup, dict) and sup.get("kind") == "image" and sup.get("src"):
            return sup
    for scene in cfg.get("scenes") or []:
        if not isinstance(scene, dict):
            continue
        sup = scene.get("support")
        if isinstance(sup, dict) and sup.get("kind") == "animation" and sup.get("art"):
            return sup
    return None


def build_cover_html(cfg: dict) -> str:
    """Build a standalone, deterministic, subtitle-free 1080x1920 cover HTML."""
    world = worlds.get(cfg.get("world"))
    line1, line2 = _cover_lines(cfg)
    hero = _hero_visual(cfg)
    first = (cfg.get("scenes") or [{}])[0]
    tone = first.get("tone") or "merakli"
    expr = blocking._EXPRESSIONS.get(tone, blocking._EXPRESSIONS["merakli"])
    world_css = worlds.world_css(world)

    visual_markup = ""
    if hero and hero.get("kind") == "image":
        src = html_lib.escape(str(hero["src"]), quote=True)
        alt = html_lib.escape(str(hero.get("alt") or line1), quote=True)
        visual_markup = (
            f'<div class="cover-media">'
            f'<img src="{src}" alt="{alt}">'
            f'<div class="cover-scrim"></div>'
            f'</div>'
        )
    elif hero and hero.get("kind") == "animation":
        import scene_art
        visual_markup = f'<div class="cover-media cover-art">{scene_art.markup(hero["art"])}</div>'

    komur = build.komur_svg(world)
    expr_set = "\n      ".join([
        f'gsap.set("#brow-left", {{y: {expr["bl"][0]}, rotation: {expr["bl"][1]}, svgOrigin: "140 154"}});',
        f'gsap.set("#brow-right", {{y: {expr["br"][0]}, rotation: {expr["br"][1]}, svgOrigin: "260 154"}});',
        f'gsap.set("#ear-left", {{rotation: {expr["el"]}, svgOrigin: "130 165"}});',
        f'gsap.set("#ear-right", {{rotation: {expr["er"]}, svgOrigin: "270 165"}});',
        f'gsap.set("#expr-lid-l", {{scaleY: {expr["ll"]}, svgOrigin: "140 160"}});',
        f'gsap.set("#expr-lid-r", {{scaleY: {expr["lr"]}, svgOrigin: "260 160"}});',
        f'gsap.set("#cheek-l", {{y: {expr["cl"]}}});',
        f'gsap.set("#cheek-r", {{y: {expr["cr"]}}});',
        f'gsap.set("#pupil-l", {{scaleX: {expr["ps"]}, scaleY: {expr["ps"]}, svgOrigin: "140 218"}});',
        f'gsap.set("#pupil-r", {{scaleX: {expr["ps"]}, scaleY: {expr["ps"]}, svgOrigin: "260 218"}});',
        f'gsap.set("#tail", {{rotation: {expr["tail"]}, svgOrigin: "286 480"}});',
        f'gsap.set("#komur .lid", {{scaleY: 0, transformOrigin: "50% 0%"}});',
        f'gsap.set("#mouth", {{scaleY: 0.03, transformOrigin: "50% 50%"}});',
        *[f'gsap.set("#mouth-{s}", {{opacity: {1 if s == expr["mouth"] else 0}}});'
          for s in ("neutral", "smile", "serious", "smirk")],
    ])

    # The illustration already contains the character.
    import visuals
    hybrid_css = ""
    if hero and hero.get("kind") == "image" and visuals.is_hybrid(cfg):
        komur = expr_set = ""
        hybrid_css = """
        .cover-media { inset: 0; height: auto; border: none; border-radius: 0; }
        .cover-head { z-index: 1; top: 305px; left: 170px; right: auto; max-width: 720px;
                      text-align: left; align-items: flex-start; }
        .cover-badge { display: none; }
        .cover-l1, .cover-l2 { font: 900 82px/1.04 'Arial Black', sans-serif;
                               letter-spacing: -3px; color: #fff6de; text-shadow: 0 4px 12px #291109; }
        """

    return f"""<!doctype html>
<html lang="tr">
  <head>
    <meta charset="utf-8" />
    <title>{html_lib.escape(line1 + ' ' + line2)}</title>
    <script src="assets/vendor/gsap-3.15.0.min.js"></script>
    <style>
      @font-face {{ font-family: "Anton"; font-weight: 400; font-display: block; src: url("assets/fonts/anton-latin.woff2") format("woff2"); unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD; }}
      @font-face {{ font-family: "Anton"; font-weight: 400; font-display: block; src: url("assets/fonts/anton-latin-ext.woff2") format("woff2"); unicode-range: U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF; }}
      @font-face {{ font-family: "Inter"; font-weight: 400 900; font-display: block; src: url("assets/fonts/inter-latin.woff2") format("woff2"); unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD; }}
      @font-face {{ font-family: "Inter"; font-weight: 400 900; font-display: block; src: url("assets/fonts/inter-latin-ext.woff2") format("woff2"); unicode-range: U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF; }}
      :root {{
        --ground: #0d1322; --ground-2: #1b2a4a; --ink: #ffffff; --accent: #ffd43b;
        --muted: #9fb0d0; --card: #f4efe3; --card-ink: #151821;
        --font-display: "Anton", sans-serif; --font-body: "Inter", system-ui, sans-serif;
      }}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: radial-gradient(ellipse 90% 60% at 50% 78%, var(--ground-2), var(--ground) 70%); }}
      #root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; color: var(--ink); font-family: var(--font-body); }}
      .dots {{ position: absolute; inset: 0; background-image: radial-gradient(#ffffff14 2px, transparent 2px); background-size: 54px 54px; }}
      {world_css}
      .cover-media {{ position: absolute; left: 70px; right: 70px; top: 560px; height: 760px; border-radius: 36px; overflow: hidden; box-shadow: 0 28px 80px rgba(0,0,0,0.48); border: 4px solid rgba(255,255,255,0.16); }}
      .cover-media img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
      .cover-media.cover-art svg {{ width: 100%; height: 100%; display: block; }}
      .cover-scrim {{ position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,0.10) 0%, rgba(0,0,0,0.0) 55%, rgba(0,0,0,0.42) 100%); }}
      .cover-head {{ position: absolute; left: 68px; right: 68px; top: 185px; text-align: center; display: flex; flex-direction: column; gap: 12px; z-index: 4; }}
      .cover-l1 {{ font-family: var(--font-display); font-weight: 400; font-size: 94px; line-height: 1.06; letter-spacing: 1px; color: var(--ink); text-transform: uppercase; text-shadow: 0 8px 0 rgba(0,0,0,0.42); }}
      .cover-l2 {{ font-family: var(--font-display); font-weight: 400; font-size: 112px; line-height: 1.04; letter-spacing: 1px; color: var(--accent); text-transform: uppercase; text-shadow: 0 10px 0 rgba(0,0,0,0.46); }}
      .cover-badge {{ display: inline-block; align-self: center; padding: 10px 28px; border-radius: 999px; background: var(--accent); color: var(--accent-ink, #141720); font: 800 30px/1 var(--font-body); letter-spacing: 3px; margin-bottom: 10px; }}
      #komur {{ position: absolute; left: 50%; bottom: -24px; width: 470px; margin-left: -235px; z-index: 6; overflow: visible; filter: drop-shadow(0 20px 36px rgba(0,0,0,0.45)); }}
      {hybrid_css}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="cover" data-start="0" data-duration="{2 if hybrid_css else 1}" data-width="1080" data-height="1920">
      <div class="dots"></div>{'' if hybrid_css else world.decor}
      <div class="cover-head">
        <span class="cover-badge">KÖMÜR</span>
        <div class="cover-l1">{html_lib.escape(line1)}</div>
        <div class="cover-l2">{html_lib.escape(line2)}</div>
      </div>
      {visual_markup}
      {komur}
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {expr_set}
      window.__timelines["cover"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


def render_cover(cfg: dict, target: Path, *, root: Path | None = None) -> Path:
    """Render a dedicated cover PNG using HyperFrames snapshot."""
    root = Path(root or build.ROOT).resolve()
    target = Path(target)
    source = build_cover_html(cfg)
    with tempfile.TemporaryDirectory(prefix="cover-", dir=root / ".build", ignore_cleanup_errors=True) as scratch:
        folder = Path(scratch)
        (folder / "index.html").write_text(source, encoding="utf-8")
        delivery.render_assets(root, folder, source)
        frames = folder / "frames"
        build._hyperframes(["snapshot", "--at", "0.2", "--output", str(frames)], cwd=folder)
        pngs = sorted(frames.glob("frame-*.png"))
        if not pngs:
            raise ValueError("Özel kapak karesi üretilemedi.")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pngs[0], target)
        return target
