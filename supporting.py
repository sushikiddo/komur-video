"""Explanatory media/models timed against the narrator's displayed words."""
from __future__ import annotations

import html
import json
from pathlib import Path
import re

import bgart
import narration
import brand
import scene_art
import layouts

ROOT = Path(__file__).resolve().parent
KINDS = ('diagram', 'image', 'video', 'catalog', 'animation')
MODELS = ('journey', 'boundary', 'expansion', 'flow', 'comparison', 'cycle', 'circuit', 'orbit', 'balance', 'network')
KEEP_CARD_VISUALS = ('vs', 'chain', 'number')


def keeps_card(scene):
    return layouts.has_card(scene) and scene.get('visual') in KEEP_CARD_VISUALS


def media_path(src, root=ROOT):
    if not isinstance(src, str) or not src.startswith('assets/') or '\\' in src or ':' in src:
        raise ValueError('Görsel yolu assets/ altında olmalı.')
    path = (root / src).resolve()
    if not path.is_relative_to((root/'assets').resolve()) or not path.is_file():
        raise ValueError('Görsel dosyası assets/ içinde bulunamadı.')
    return path


def validate(cfg, root=ROOT):
    import check_scenes
    scenes=cfg.get('scenes',[]) if isinstance(cfg,dict) else []
    errors=check_scenes.validate_cinema(scenes)
    for s in scenes if isinstance(scenes,list) else []:
        n=len(narration.words(s.get('text',''))) if isinstance(s,dict) else 0
        if isinstance(s,dict) and 'visual_plan' in s:
            errors.extend(f'HATA: [{s.get("id","?")}] {e}' for e in scene_art.validate_plan(s['visual_plan'],n))
        if not isinstance(s,dict) or 'support' not in s:
            continue
        a=s['support']; sid=s.get('id','?')
        def error(message): errors.append(f'HATA: [{sid}] destek görseli: {message}')
        if not isinstance(a,dict) or a.get('kind') not in KINDS:
            error('kind diagram/image/video/catalog/animation olmalı.'); continue
        if a.get('presentation','card') not in ('card','scene'):
            error('presentation card veya scene olmalı.')
        if 'focus' in a:
            for message in scene_art.validate_focus(a['focus']):error(message)
            if a['kind'] not in ('image','video','animation') or a.get('presentation')!='scene':
                error('Odak yalnız geniş image/video/animation sahnesinde kullanılır.')
        for key,maximum in (('alt',240),('title',100),('credit',500),('source',500),('license',500)):
            v=a.get(key)
            if (key=='alt' or v is not None) and (not isinstance(v,str) or not v.strip() or len(v)>maximum):
                error(f'{key} boş olmayan en fazla {maximum} karakterlik metin olmalı.')
        for key in ('at_word','reveal_word'):
            if key in a and (type(a[key]) is not int or not 1<=a[key]<=n):
                error(f'{key} 1–{n} arası kelime numarası olmalı.')
        if type(a.get('at_word',1)) is int and type(a.get('reveal_word',n)) is int and a.get('at_word',1)>a.get('reveal_word',n):
            error('Açıklama görselden önce açılamaz.')
        if a['kind']=='diagram':
            if a.get('model') not in MODELS: error('Bilinmeyen açıklayıcı model.')
            labels=a.get('labels',[])
            if not isinstance(labels,list) or not 2<=len(labels)<=4 or any(not isinstance(x,str) or not x.strip() or len(x)>55 for x in labels):
                error('Model için 2–4 kısa etiket yaz (her biri en fazla 55 karakter).')
        elif a['kind']=='animation':
            for message in scene_art.validate(a.get('art'),n):error(message)
        elif a['kind']=='catalog':
            q=a.get('query')
            if not isinstance(q,str) or not re.fullmatch(r'[A-Za-z][A-Za-z -]{0,79}',q) or not 1<=len(q.split())<=4:
                error('Katalog sorgusu 1–4 kelimelik İngilizce nesne olmalı.')
        else:
            try:
                p=media_path(a.get('src'),root)
                allowed=('.mp4','.webm','.mov') if a['kind']=='video' else ('.png','.jpg','.jpeg','.webp','.svg')
                if p.suffix.lower() not in allowed: error('Dosya türü seçilen görsele uymuyor.')
            except (ValueError,OSError): error('Dosya assets/ altında mevcut bir yerel görsel/video olmalı.')
            if not a.get('credit'): error('Gerçek görsel/video için kaynak/kredi yaz.')
    return errors


def resolve(cfg, root=ROOT):
    """Reuse the existing catalog/cache; a missing proof asset fails before paid narration."""
    for s in cfg.get('scenes',[]):
        a=s.get('support',{})
        if a.get('kind')=='catalog':
            if a.get('resolved_query') == a['query']:
                try:
                    media_path(a.get('src'),root)
                    s['_support_src']=a['src']
                    continue
                except (ValueError,OSError):
                    pass
            candidate={'id':s['id'],'bg':a['query']}
            bgart.ensure_icons({'scenes':[candidate]},root=root)
            if '_bgart' not in candidate:
                raise ValueError(f"{s['id']}: katalog görseli alınamadı; sorguyu değiştir veya yerel bir görsel seç.")
            import hashlib
            import shutil
            original=root/candidate['_bgart']['main']
            target=root/'assets/support'/f'{hashlib.sha256(original.read_bytes()).hexdigest()[:24]}.png'
            target.parent.mkdir(parents=True,exist_ok=True)
            if not target.is_file():shutil.copy2(original,target)
            a['src']=f'assets/support/{target.name}'
            a['resolved_query']=a['query']
            a.setdefault('credit','HeyGen ikon kataloğu')
            s['_support_src']=a['src']


def word_time(scene, number, fallback=0):
    wt=scene.get('wt',[])
    if type(number) is int and 1<=number<=len(wt): return wt[number-1][1]
    return scene['start']+fallback


def _diagram(a):
    model=a['model']
    if model=='journey':
        body='<path d="M65 205 Q300 80 560 205" fill="none" stroke="currentColor" stroke-width="5" stroke-dasharray="10 12"/><g class="traveller"><path d="M65 185 L108 205 L65 225 L77 205 Z" fill="var(--accent)"/></g><path class="answer" d="M555 115 V285" stroke="var(--accent)" stroke-width="8" stroke-dasharray="12 10"/>'
    elif model=='boundary':
        body='<circle cx="300" cy="190" r="145" fill="var(--accent)" fill-opacity=".12" stroke="var(--accent)" stroke-width="4" stroke-dasharray="9 8"/><circle cx="300" cy="190" r="9" fill="currentColor"/><path d="M300 190 H438" stroke="currentColor" stroke-width="3"/><g class="answer"><circle cx="530" cy="130" r="12" fill="var(--accent)"/><circle cx="80" cy="240" r="10" fill="var(--accent)"/><path d="M460 60 L575 300" stroke="currentColor" stroke-width="2" stroke-dasharray="4 12"/></g>'
    elif model=='expansion':
        points=[(x,y) for x in (200,300,400) for y in (100,190,280)]
        body='<g class="expanding">'+''.join(f'<circle cx="{x}" cy="{y}" r="9" fill="var(--accent)"/>' for x,y in points)+'</g><path class="answer" d="M170 190 H70 M430 190 H540" stroke="currentColor" stroke-width="4"/>'
    elif model=='flow':
        body='<path d="M100 110 H300 V270 H500" fill="none" stroke="var(--accent)" stroke-width="5" stroke-dasharray="9 7"/>'+''.join(f'<circle class="{cls}" cx="{x}" cy="{y}" r="35" fill="var(--accent)"/>' for x,y,cls in [(100,110,'step'),(300,110,'step'),(300,270,'answer'),(500,270,'answer')])
    elif model=='comparison':
        body='<g class="before"><circle cx="165" cy="185" r="100" fill="none" stroke="currentColor" stroke-width="6"/><path d="M120 140 L210 230 M210 140 L120 230" stroke="currentColor" stroke-width="8"/></g><g class="answer"><circle cx="445" cy="185" r="100" fill="var(--accent)" fill-opacity=".12" stroke="var(--accent)" stroke-width="6"/><path d="M390 185 L430 225 L505 140" fill="none" stroke="var(--accent)" stroke-width="9"/></g>'
    elif model=='circuit':
        body='<path d="M110 110H275M335 110H510V285H110V110" fill="none" stroke="currentColor" stroke-width="7"/><path class="mechanism" d="M275 110L335 70" stroke="var(--accent)" stroke-width="9"/><path d="M100 175H120M90 195H130" stroke="currentColor" stroke-width="7"/><circle cx="510" cy="190" r="35" fill="var(--accent)" fill-opacity=".12" stroke="var(--accent)" stroke-width="6"/><circle class="answer" cx="510" cy="190" r="27" fill="var(--accent)"/><path d="M490 170L530 210M530 170L490 210" stroke="currentColor" stroke-width="3"/>'
    elif model=='orbit':
        body='<circle cx="300" cy="190" r="48" fill="var(--accent)"/><ellipse cx="300" cy="190" rx="210" ry="120" fill="none" stroke="currentColor" stroke-width="4" stroke-dasharray="8 8"/><g class="mechanism"><circle cx="510" cy="190" r="16" fill="currentColor"/><path d="M510 190V235" stroke="currentColor" stroke-width="3"/></g><path class="answer" d="M480 190H365L385 176M365 190L385 204" fill="none" stroke="var(--accent)" stroke-width="5"/>'
    elif model=='balance':
        body='<path d="M300 130V320M235 325H365" stroke="currentColor" stroke-width="10"/><g class="mechanism"><path d="M120 130H480" stroke="var(--accent)" stroke-width="9"/><path d="M130 130L90 260H170ZM470 130L430 260H510Z" fill="var(--accent)" fill-opacity=".12" stroke="currentColor" stroke-width="3"/><rect x="111" y="227" width="38" height="33" fill="currentColor"/><rect class="answer" x="450" y="215" width="40" height="45" fill="var(--accent)"/></g>'
    elif model=='network':
        body='<path d="M100 190L300 80L510 190L300 300Z M100 190H510M300 80V300" fill="none" stroke="currentColor" stroke-width="4"/>'+''.join(f'<circle cx="{x}" cy="{y}" r="30" fill="var(--accent)"/>' for x,y in [(100,190),(300,80),(510,190),(300,300)])+'<g class="mechanism"><rect x="80" y="175" width="40" height="30" rx="4" fill="currentColor" stroke="var(--paper,#f5f1e7)" stroke-width="4"/></g><path class="answer" d="M489 187L505 204L532 173" fill="none" stroke="currentColor" stroke-width="6"/>'
    else:
        body='<circle cx="300" cy="185" r="125" fill="none" stroke="var(--accent)" stroke-width="8"/><path d="M410 105 L442 160 L383 155" fill="var(--accent)"/><circle class="traveller" cx="300" cy="60" r="15" fill="currentColor"/><path class="answer" d="M265 185 H335 M300 150 V220" stroke="currentColor" stroke-width="5"/>'
    return f'<svg class="model model-{model}" viewBox="0 0 620 380" aria-hidden="true">{body}</svg>'


def markup(scene):
    a=scene.get('support')
    if not a:return ''
    e=lambda value:html.escape(str(value),quote=True)
    cinema=layouts.layout_of(scene)=='sinema'
    start=scene['start'] if cinema else word_time(scene,a.get('at_word'),.05)
    end=scene['start']+scene['dur']
    if a['kind']=='diagram':
        visual=_diagram(a)
    elif a['kind']=='animation':
        visual=scene_art.markup(a['art'])
    elif a['kind']=='video':
        visual=f'<video id="support-video-{e(scene["id"])}" class="clip support-media" data-start="{start:.4f}" data-duration="{max(.01,end-start):.4f}" src="{e(a["src"])}" muted playsinline></video>'
    elif a['kind']=='catalog':
        src=scene.get('_support_src',a.get('src',''))
        visual=f'<div class="support-media catalog-illustration" style="--catalog-image:url(\'{e(src)}\')"></div>'
    else:
        src=scene.get('_support_src',a.get('src',''))
        visual=f'<img class="support-media" src="{e(src)}" alt="{e(a["alt"])}">'
        if cinema and a.get('second_src'):
            visual+=f'<img class="support-media support-second" src="{e(a["second_src"])}" alt="">'
    labels=a.get('labels',[])
    labels_html=''.join(f'<span>{e(x)}</span>' for x in labels)
    bg=not cinema and keeps_card(scene)
    if cinema or a.get('presentation')=='scene':
        cls=' support-cinema' if cinema else (' support-bg' if bg else '')
        return f'<div class="support support-scene{cls}" role="img" aria-label="{e(a["alt"])}"><div class="support-frame">{visual}</div></div>'
    title=brand.visible_caption(a.get('title'))
    title_html=f'<div class="support-title">{e(title)}</div>' if title else ''
    cls=' support-bg' if bg else ''
    return (f'<div class="support{cls}" role="img" aria-label="{e(a["alt"])}">'
            f'{title_html}{visual}<div class="support-labels">{labels_html}</div></div>')


def attributed_post(cfg):
    """Keep attribution with each platform description rather than burning it into the shot."""
    import copy
    post=copy.deepcopy(cfg['post']);notes=[]
    for scene in cfg.get('scenes',[]):
        a=scene.get('support',{})
        if a.get('kind') not in ('image','video','catalog','animation'):continue
        parts=[a.get(k) for k in ('credit','source','license')]
        parts=[v.strip() for v in parts if isinstance(v,str) and v.strip() and v.strip()!='unknown']
        line=' · '.join(dict.fromkeys(parts))
        if line and line not in notes and not all(p in post.get('description','') for p in parts):notes.append(line)
    if notes:post['description']=post.get('description','')+'\n\nGörsel kaynakları:\n'+'\n'.join(notes)
    return post


def animation(scene):
    a=scene.get('support')
    if not a:return ''
    selector=f'#sc-{scene["id"]} .support'
    if a['kind']=='video':
        selector=f'#support-layer-{scene["id"]} .support'
    cinema=layouts.layout_of(scene)=='sinema'
    start=scene['start'] if cinema else word_time(scene,a.get('at_word'),.05)
    reveal=word_time(scene,a.get('reveal_word'),min(scene['speech']*.55,2.0))
    end=scene['start']+scene['dur']
    reveal=max(start,min(reveal,end-.15))
    lines=([f'tl.set("{selector}", {{opacity: 1}}, {start:.3f});'] if cinema else
           [f'tl.fromTo("{selector}", {{opacity: 0}}, {{opacity: 1, duration: 0.22, immediateRender: false}}, {start:.3f});'])
    if a['kind']=='animation':
        lines.append(scene_art.animation(a['art'],selector,start,end,scene.get('wt',())))
    if a['kind']=='video':
        lines.append(f'tl.to("{selector}", {{opacity: 0, duration: 0.12}}, {max(start,end-.12):.3f});')
    shots=layouts.shots_of(scene)
    if cinema and (cut:=layouts.second_cut(scene)) is not None:
        lines.append(f'tl.set("{selector} .support-second", {{opacity: 0}}, {start:.4f});')
        lines.append(f'tl.set("{selector} .support-second", {{opacity: 1}}, {scene["start"]+cut:.4f});')
    if shots:
        for i,shot in enumerate(shots):
            at=scene['start']+shot['at']
            until=scene['start']+shots[i+1]['at'] if i+1<len(shots) else end
            # Kesmede kadrajı sıfırla; sonraki hareket ters yöne aksın.
            scale=shot['scale']
            target_scale=min(1.35,scale+.04) if i%2==0 else max(1,scale-.04)
            if target_scale==scale:target_scale=max(1,scale-.04)
            drift=min(1,(min(scale,target_scale)-1)*min(shot['x'],100-shot['x']))
            direction=1 if i%2==0 else -1
            initial={'scale':scale,'transformOrigin':f'{shot["x"]}% {shot["y"]}%',
                     'xPercent':-direction*drift,'yPercent':0}
            final={'scale':round(target_scale,4),'xPercent':direction*drift,
                   'duration':round(until-at,4),'ease':'none','immediateRender':False}
            frame=f'{selector} .support-frame'
            lines.append(f'tl.set("{selector} .support-media", {{objectPosition: "{shot["x"]}% {shot["y"]}%"}}, {at:.4f});')
            lines.append(f'tl.set("{frame}", {json.dumps(initial)}, {at:.4f});')
            lines.append(f'tl.fromTo("{frame}", {json.dumps(initial)}, {json.dumps(final)}, {at:.4f});')
    elif 'shots' not in a and not cinema and 'focus' in a and a.get('presentation')=='scene':
        focus=a['focus']
        origin=f'{focus["x"]}% {focus["y"]}%'
        duration=min(.65,max(.01,end-reveal-.08))
        lines.append(f'tl.fromTo("{selector} .support-frame", {{scale: 1, transformOrigin: "{origin}"}}, {{scale: {focus["scale"]}, duration: {duration:.3f}, ease: "power2.inOut", immediateRender: false}}, {reveal:.3f});')
    if a['kind']=='diagram':
        lines.append(f'tl.fromTo("{selector} .answer", {{opacity: 0}}, {{opacity: 1, duration: 0.25, immediateRender: false}}, {reveal:.3f});')
        lines.append(f'tl.to("{selector} .support-labels span:not(:first-child)", {{opacity: 1, duration: 0.2}}, {reveal:.3f});')
        model=a['model']
        if model=='journey':lines.append(f'tl.to("{selector} .traveller", {{x: 360, duration: {max(.1,end-start-.3):.3f}, ease: "power1.inOut"}}, {start:.3f});')
        elif model=='expansion':lines.append(f'tl.to("{selector} .expanding", {{scale: 1.45, transformOrigin: "50% 50%", duration: {max(.1,end-start-.3):.3f}, ease: "none"}}, {start:.3f});')
        elif model=='cycle':lines.append(f'tl.to("{selector} .traveller", {{rotation: 300, svgOrigin: "300 185", duration: {max(.1,end-start-.3):.3f}, ease: "none"}}, {start:.3f});')
        elif model=='circuit':lines.append(f'tl.to("{selector} .mechanism", {{rotation: 34, svgOrigin: "275 110", duration: 0.3}}, {reveal:.3f});')
        elif model=='orbit':lines.append(f'tl.to("{selector} .mechanism", {{rotation: 180, svgOrigin: "300 190", duration: {max(.1,end-start-.3):.3f}, ease: "none"}}, {start:.3f});')
        elif model=='balance':lines.append(f'tl.to("{selector} .mechanism", {{rotation: 10, svgOrigin: "300 130", duration: 0.5}}, {reveal:.3f});')
        elif model=='network':lines.append(f'tl.to("{selector} .mechanism", {{x: 410, duration: {max(.1,reveal-start):.3f}, ease: "power1.inOut"}}, {start:.3f});')
    return '\n'.join(lines)


CSS='''
      #root.story-film #komur { aspect-ratio: 400 / 640; height: auto; }
      .support-layer { position: absolute; inset: 0; pointer-events: none; }
      #root .scene.with-support .col, #root.story-film .scene.with-support .col { position: absolute; inset: 0; display: block; padding: 0; z-index: 2; }
      #root.story-film .scene .head { position: absolute; top: 300px; left: 120px; right: 200px; margin: 0 !important; width: auto; }
      #root.story-film .scene .head:where(:not(.dev-fit-short)) .l1 { font-size: 44px !important; letter-spacing: 3px; line-height: 1.5; }
      #root.story-film .scene .head:where(:not(.dev-fit-short)) .l2 { font-size: 70px !important; line-height: 1.35; margin-top: 16px; }
      #root .scene.with-support:not(.keep-card) .card { display: none; }
      #root.story-film .scene.with-support.keep-card .col { position: absolute; inset: 0; display: flex; flex-direction: column; padding: 220px 70px 0 !important; gap: 36px; z-index: 2; }
      #root.story-film .scene.with-support.keep-card .col > .head { position: relative; top: 0; left: 0; right: 0; margin: 0 20px !important; width: auto; z-index: 2; }
      #root.story-film .scene.with-support.keep-card .col > .card { position: relative; top: 0; left: 0; right: 0; margin: 0 !important; width: auto; z-index: 2; }
      #root.story-film .scene.lay-dev .col { position: absolute; left: 0; right: 0; top: 150px; height: 870px; max-height: 870px; display: flex; flex-direction: column; justify-content: center; padding: 0 60px; }
      #root.story-film .scene.lay-dev .col > .head { position: relative; top: 0; left: 0; right: 0; width: auto; line-height: 1.25; }
      .support { position: absolute; top: 520px; left: 120px; right: 300px; height: 510px; color: var(--ink); --accent: var(--ink); opacity: 0; }
      .support .answer, .support .support-labels span:not(:first-child) { opacity: 0; }
      .support-label { font: 700 28px var(--font-body); letter-spacing: 2px; color: var(--accent); }
      .support-title { font: 800 34px var(--font-body); margin-top: 12px; }
      .support .model { width: 100%; height: 350px; overflow: visible; }
      .support-labels { display: flex; justify-content: space-between; gap: 18px; font: 700 28px/1.2 var(--font-body); }
      .support-labels span { flex: 1; }
      .support-credit { font: 500 28px var(--font-body); margin-top: 14px; }
      .support-media { width: 100%; height: 340px; object-fit: contain; margin: 16px 0; background: #f5f1e7; border-radius: 18px; }
      #root.story-film .support.support-scene { top:500px; left:70px; right:70px; height:600px; overflow:hidden; border-radius:20px; }
      .support.support-scene .support-frame { width:100%; height:100%; }
      .support.support-scene .support-media { display:block; width:100%; height:100%; margin:0; object-fit:cover; border-radius:0; }
      #root .support.support-bg, #root.story-film .support.support-scene.support-bg { inset: 0; top: 0; left: 0; right: 0; bottom: 0; height: auto; border-radius: 0; overflow: hidden; z-index: 0; }
      #root .support.support-bg .support-frame { width: 100%; height: 100%; }
      #root .support.support-bg .support-media { display: block; width: 100%; height: 100%; margin: 0; object-fit: cover; border-radius: 0; opacity: 0.35; background: transparent; }
      #root.story-film:has(.keep-card) #komur { z-index: 8; }
      .catalog-illustration { background: var(--accent); border-radius: 0; -webkit-mask: var(--catalog-image) center/contain no-repeat; mask: var(--catalog-image) center/contain no-repeat; }
      #root.story-film .sub, #root.story-film .sub.high { top: 1060px; left: 120px; right: 300px; }
      #root.story-film .sub span { font-size: 44px; line-height: 1.18; padding: 10px 18px; }
      #root.story-film .sub.card-sub, #root.story-film .sub.card-sub.high { top: 1260px; left: 100px; right: 300px; }
      #root.story-film .support.support-cinema { inset:0; height:auto; border-radius:0; }
      .support-cinema::after { content:""; position:absolute; inset:0; pointer-events:none; background:linear-gradient(to bottom,rgba(0,0,0,.72),transparent 30%,transparent 55%,rgba(0,0,0,.8)); }
      #root.story-film .scene.lay-sinema .head { top:220px; left:108px; right:108px; z-index:2; color:#fff; text-shadow:0 2px 6px #000; }
      #root.story-film .scene.lay-sinema .head .l1 { font-size:40px !important; }
      #root.story-film .scene.lay-sinema .head .l2 { font-size:84px !important; line-height:1.1; }
      #root.story-film .scene.lay-sinema .head span { color:#fff; }
      #root.story-film .sub.cinema-sub, #root.story-film .sub.cinema-sub.high { top:760px; left:60px; right:60px; color:#fff; }
      #root.story-film .sub.cinema-sub span { background:none !important; border:0 !important; box-shadow:none !important; color:#fff !important; font-size:112px; line-height:1.05; padding:0; text-align:center; text-transform:uppercase; text-shadow:0 4px 14px #000, 0 0 3px #000; }
      #root.story-film .support-cinema .support-second { position:absolute; inset:0; }
      #root.story-film:has(.support-cinema) #komur { z-index:8; bottom:24px; }
'''
