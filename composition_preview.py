"""No-cost visual rehearsal using the same composition builder and estimated words."""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path
import re
import urllib.parse

import build
import bgart
import check_scenes
import narration
import supporting
import blocking
import storytelling
import worlds
import delivery
import sfx
import visuals

ASSET_TYPES={'.png','.jpg','.jpeg','.webp','.svg','.woff2','.mp4','.webm','.mov'}


def timed_draft(cfg):
    work=copy.deepcopy(cfg);now=0.0
    gap=work.get('gap',.16)
    gap=float(gap) if type(gap) in (float,int) and math.isfinite(gap) and 0<=gap<=2 else .16
    for scene in work['scenes']:
        words=narration.words(scene['text']);weights=[]
        for word in words:
            weights.append(max(.24,min(.62,.17+len(word)*.032))+( .16 if word.endswith(('.', '?','!','…')) else .06 if word.endswith((',',':',';')) else 0))
        scene['start']=round(now,4);scene['wt']=[]
        for word,weight in zip(words,weights):
            scene['wt'].append((word,round(now,4),round(now+weight*.88,4)));now+=weight
        scene['speech']=round(now-scene['start'],4)
        scene['dur']=round(scene['speech']+gap,4);now+=gap
    work['scenes'][-1]['dur']+=build.TAIL
    work['_envelope']=[]
    return work,round(now+build.TAIL,4)


def _validate(cfg,root):
    errors=check_scenes.validate_root(cfg)
    if errors:raise ValueError('\n'.join(errors))
    errors+=narration.validate(cfg)+supporting.validate(cfg,root=root)+blocking.validate(cfg)+storytelling.validate(cfg)[0]
    scenes=cfg['scenes']
    errors+=check_scenes.validate_scenes(scenes)[0]
    for scene in scenes:
        if not isinstance(scene,dict):continue
        if not isinstance(scene.get('head'),list) or len(scene['head'])!=2:errors.append('Başlık iki satır olmalı.')
    try:worlds.get(cfg.get('world'))
    except (KeyError,TypeError):errors.append('Görsel dünya bulunamadı.')
    import direction
    errors+=direction.validate(cfg)
    errors+=delivery.validate(cfg)+sfx.validate(cfg,root)
    if errors:raise ValueError('\n'.join(errors))


def create(cfg,root):
    cfg=check_scenes.public_config(cfg)
    root=Path(root);_validate(cfg,root)
    timed,total=timed_draft(cfg)
    archive_errors=[]
    missing=visuals.preview(timed,root=root,errors=archive_errors)
    # Source fingerprints and resolved visual state prevent serving an older render after code/archive changes.
    fingerprint=''.join((Path(__file__).parent/name).read_text(encoding='utf-8') for name in ('composition_preview.py','build.py','direction.py','supporting.py','blocking.py','scene_art.py','visuals.py'))
    visual_state=[{
        'id':s.get('id'),
        'src':(s.get('support') or {}).get('src'),
        'second_src':(s.get('support') or {}).get('second_src'),
        'card_media':s.get('card_media'),
    } for s in timed.get('scenes',[])]
    key=hashlib.sha256((json.dumps(cfg,ensure_ascii=False,sort_keys=True)+json.dumps(visual_state,ensure_ascii=False,sort_keys=True)+fingerprint).encode()).hexdigest()[:32]
    folder=root/'.build/visual-previews'/key
    url=f'/draft-preview/{key}/index.html'
    frames=[{'id':s['id'],'index':i,'start':s['start'],'duration':s['dur'],
             'mid':round(s['start']+s['speech']*.6,3),'text':s['text'],
             'action':s.get('stage',{}).get('action') or s.get('blocking') or 'anlat',
             'url':url+'?at='+str(round(s['start']+s['speech']*.6,3))} for i,s in enumerate(timed['scenes'])]
    warnings=[]
    if archive_errors:
        warnings.append(f'Arşiv görseli alınamadı ({len(archive_errors)} sahne); bu sahneler ücretsiz provada görselsiz gösteriliyor.')
    not_found=[sid for sid in missing if sid not in archive_errors]
    if not_found:
        warnings.append(f'{len(not_found)} sahne arşivde bulunamadı, ücretsiz provada görselsiz gösteriliyor; gerçekçi görüntü üretimde hazırlanır.')
    result={'ok':True,'url':url,'duration':total,'timing':'estimated','frames':frames,'warnings':warnings}
    if (folder/'index.html').is_file():return result
    # Match production media preparation on the rehearsal copy, never the user's draft.
    supporting.resolve(timed,root=root)
    bgart.ensure_icons(timed,root=root)
    build.build_html(timed,total,output_root=folder)
    page=folder/'index.html'
    source=page.read_text(encoding='utf-8')
    source=re.sub(r'<audio\b[\s\S]*?</audio>','',source)
    source=source.replace('</body>',DRIVER.replace('__TOTAL__',str(total))+'</body>')
    # Scale the 1080x1920 stage into a fixed-aspect iframe without changing authored geometry.
    source=source.replace('</style>','html,body{width:100%;height:100%;background:#10141b;}#root{width:1080px;height:1920px;transform-origin:0 0;}</style>')
    page.write_text(source,encoding='utf-8')
    return result


def page_file(root,url):
    match=re.fullmatch(r'/draft-preview/([a-f0-9]{32})/index\.html',urllib.parse.urlsplit(url).path)
    if not match:return None
    file=Path(root)/'.build/visual-previews'/match[1]/'index.html'
    return file if file.is_file() else None


def asset_file(root,relative):
    relative=urllib.parse.unquote(relative)
    if not relative.startswith('assets/') or '\\' in relative or '..' in Path(relative).parts or ':' in relative:return None
    allowed=Path(relative).suffix.lower() in ASSET_TYPES or relative=='assets/vendor/gsap-3.15.0.min.js'
    file=(Path(root)/relative).resolve();assets=(Path(root)/'assets').resolve()
    if not allowed or not file.is_relative_to(assets) or not file.is_file():return None
    return file


DRIVER='''<script>
(() => {
  const duration=__TOTAL__; let time=0, playing=false,last=0,frame=0;
  const root=document.getElementById('root');
  const clips=[...document.querySelectorAll('.clip[data-start][data-duration]')];
  function resize(){root.style.transform='scale('+Math.min(innerWidth/1080,innerHeight/1920)+')';}
  function seek(value){
    time=Math.max(0,Math.min(duration-.001,Number(value)||0));
    window.__timelines.main.seek(time);
    for(const clip of clips){const start=Number(clip.dataset.start),end=start+Number(clip.dataset.duration);clip.style.display=time>=start&&time<end?'':'none';
      if(clip.tagName==='VIDEO'&&clip.readyState>0){try{clip.currentTime=Math.max(0,time-start);}catch{}}
    }
    parent.postMessage({type:'komur-preview-time',time,duration,playing},location.origin);
  }
  function tick(now){if(!playing)return;seek(time+(now-last)/1000);last=now;if(time>=duration-.002){playing=false;return;}frame=requestAnimationFrame(tick);}
  addEventListener('message',event=>{
    if(event.source!==parent||event.origin!==location.origin||event.data?.type!=='komur-preview')return;
    if(event.data.action==='seek')seek(event.data.time);
    if(event.data.action==='play'&&!playing){if(time>=duration-.002)seek(0);playing=true;last=performance.now();frame=requestAnimationFrame(tick);}
    if(event.data.action==='pause'){playing=false;cancelAnimationFrame(frame);seek(time);}
  });
  addEventListener('resize',resize);resize();seek(Number(new URLSearchParams(location.search).get('at'))||0.05);
})();
</script>'''
