"""Platform outputs, actual finished-media checks and hash-bound human approval."""
from __future__ import annotations
import copy
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import urllib.parse
import uuid
import zipfile

import production
import output_layout

PROFILES={
    'universal':{'name':'Ortak güvenli alan','left':120,'right':300,'caption_y':1120},
    'shorts':{'name':'YouTube Shorts','left':108,'right':180,'caption_y':1160},
    'reels':{'name':'Instagram Reels','left':120,'right':200,'caption_y':1140},
    'tiktok':{'name':'TikTok','left':120,'right':300,'caption_y':1120},
}


def validate(cfg):
    value=cfg.get('delivery') if isinstance(cfg,dict) else None
    if value is None:return []
    if not isinstance(value,dict):return ['Çıktı ayarları bir nesne olmalı.']
    errors=[]
    if value.get('platform','universal') not in PROFILES:errors.append('Geçersiz çıktı platformu.')
    for key in ('clean','subtitles'):
        if key in value and type(value[key]) is not bool:errors.append(f'{key} true/false olmalı.')
    return errors


def css(cfg):
    if 'delivery' not in cfg:return ''
    p=PROFILES[cfg['delivery'].get('platform','universal')]
    return (f'#root .sub,#root .sub.high,#root.story-film .sub,#root.story-film .sub.stage-sub '
            f'{{top:{p["caption_y"]}px;left:{p["left"]}px;right:{p["right"]}px;}}'
            f'#root .scene .head,#root.story-film .scene.with-stage .head '
            f'{{top:300px;left:{p["left"]}px;right:{p["right"]}px;}}')


def _clock(value,separator):
    ms=max(0,round(value*1000));seconds,ms=divmod(ms,1000);minutes,seconds=divmod(seconds,60);hours,minutes=divmod(minutes,60)
    return f'{hours:02}:{minutes:02}:{seconds:02}{separator}{ms:03}'


def subtitles(cfg):
    import build
    rows=[]
    for scene in cfg['scenes']:
        for text,start,duration,_ in build.timed_chunks(scene):
            if not all(math.isfinite(x) for x in (start,duration)) or duration<=0:raise ValueError('Geçersiz altyazı zamanı.')
            rows.append((text.replace('\r',' ').replace('\n',' '),start,start+duration))
    srt=''.join(f'{i}\n{_clock(a,",")} --> {_clock(b,",")}\n{text}\n\n' for i,(text,a,b) in enumerate(rows,1))
    vtt='WEBVTT\n\n'+''.join(f'{_clock(a,".")} --> {_clock(b,".")}\n{html.escape(text)}\n\n' for text,a,b in rows)
    return srt,vtt


def inspect(video,expected):
    report={'errors':[],'warnings':[],'checks':[],'measured':{},'listened':False}
    def error(text):report['errors'].append(text)
    try:
        result=subprocess.run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(video)],
                              capture_output=True,text=True,check=True,timeout=30)
        info=json.loads(result.stdout);streams=info.get('streams',[])
        visual=next((s for s in streams if s.get('codec_type')=='video'),None)
        audio=next((s for s in streams if s.get('codec_type')=='audio'),None)
        seconds=float(info['format']['duration'])
        if not math.isfinite(seconds) or seconds<=0 or seconds>3600:raise ValueError()
        report['measured']['duration']=seconds
        if abs(seconds-expected)>.25:error('Çıktı süresi kompozisyonla eşleşmiyor.')
        if not visual:error('Video izi bulunamadı.')
        elif (visual.get('width'),visual.get('height'))!=(1080,1920):error('Dikey çıktı 1080×1920 değil.')
        else:report['measured'].update(width=visual['width'],height=visual['height'],fps=visual.get('avg_frame_rate'))
        if not audio:error('Ses izi bulunamadı.')
        else:
            measure=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(video),'-af',
                'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json,silencedetect=noise=-50dB:d=1.8',
                '-vn','-f','null','-'],capture_output=True,text=True,timeout=180,check=True)
            found=measure.stderr.rfind('{')
            if found<0:raise ValueError('Ses ölçümü alınamadı.')
            loudness=json.JSONDecoder().raw_decode(measure.stderr[found:])[0]
            integrated=float(loudness['input_i']);peak=float(loudness['input_tp'])
            report['measured'].update(lufs=integrated if math.isfinite(integrated) else None,
                                      true_peak_db=peak if math.isfinite(peak) else None)
            if not math.isfinite(integrated) or integrated < -60:error('Ses izi boş veya neredeyse tamamen sessiz.')
            if math.isfinite(peak) and peak>0:error('Çıktının ses tepe değeri kırpılma sınırını aşıyor.')
            gaps=[float(v) for v in re.findall(r'silence_duration:\s*([\d.]+)',measure.stderr)]
            if gaps and max(gaps)>3:report['warnings'].append(f'{max(gaps):.1f} saniyelik sessiz alanı dinleyerek kontrol et.')
        frames=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(video),'-an','-vf',
            'blackdetect=d=0.12:pix_th=0.02:pic_th=0.995,signalstats,metadata=print:key=lavfi.signalstats.YAVG',
            '-f','null','-'],capture_output=True,text=True,timeout=180,check=True)
        blanks=re.findall(r'black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)',frames.stderr)
        for a,b,length in blanks:
            report['warnings'].append(f'{float(a):.2f}–{float(b):.2f} sn arası çok koyu/boş kare: sahne niyetini kontrol et.')
            if float(length)>max(2.,seconds*.8):error('Videonun büyük kısmı boş/siyah görünüyor.')
        values=[float(n) for n in re.findall(r'lavfi.signalstats.YAVG=([\d.]+)',frames.stderr)]
        flashes=[i/30 for i in range(1,len(values)-1) if values[i]>235 and values[i]-values[i-1]>80 and values[i]-values[i+1]>80]
        if flashes:report['warnings'].append('Tek karelik parlak geçişi kontrol et: '+', '.join(f'{x:.2f} sn' for x in flashes[:8]))
        report['checks']=['Medya açıldı','Süre ve boyut ölçüldü','Bitmiş ses ölçüldü','Kareler çözüldü']
    except (OSError,ValueError,KeyError,subprocess.SubprocessError):
        error('Bitmiş medya dosyası veya ölçümü okunamadı.')
    report['ok']=not report['errors'];return report


def render_assets(root,folder,source):
    """A standalone composition receives only local referenced assets, never credentials."""
    root=Path(root).resolve();folder=Path(folder)
    for relative in set(re.findall(r'assets/[^\s"\'<>;)]+',source)):
        relative=urllib.parse.unquote(html.unescape(relative))
        path=(root/relative).resolve()
        if '\\' in relative or ':' in relative or not path.is_relative_to(root/'assets') or not path.is_file():raise ValueError('Render varlığı assets içinde bulunamadı.')
        if path.suffix.lower() not in ('.png','.jpg','.jpeg','.webp','.svg','.woff2','.m4a','.mp3','.wav','.mp4','.webm','.mov','.js'):raise ValueError('Desteklenmeyen render varlığı.')
        target=folder/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)


def _manifest(root,ident):
    if not isinstance(ident,str) or not re.fullmatch('[a-f0-9]{32}',ident):raise ValueError('Geçersiz çıktı kimliği.')
    path=Path(root)/'.studio/deliveries'/f'{ident}.json'
    data=json.loads(path.read_text(encoding='utf-8'))
    if data.get('id')!=ident or not isinstance(data.get('files'),dict):raise ValueError('Çıktı kaydı bozuk.')
    return path,data


def resolve(root,out,ident,name):
    try:
        if not isinstance(name,str) or Path(name).name!=name or any(x in name for x in ('/','\\',':','..','%')):return None
        _,data=_manifest(root,ident);item=data['files'].get(name)
        if not item:return None
        path=Path(item['path']).resolve();out=Path(out).resolve()
        return path if (output_layout.contains(out,path) and path.is_file()
                        and production.digest(path)==item.get('sha256')) else None
    except (OSError,ValueError,KeyError,TypeError):return None


def register(root,out,cfg,files,report):
    ident=uuid.uuid4().hex;records={};roles={}
    for role,raw in files.items():
        path=Path(raw).resolve()
        if not output_layout.contains(out,path) or not path.is_file():raise ValueError('Çıktı klasörü dışındaki dosya kaydedilemez.')
        records[path.name]={'path':str(path),'sha256':production.digest(path)};roles[role]=path.name
    video=Path(files['video'])
    data={'id':ident,'slug':cfg['slug'],'platform':cfg.get('delivery',{}).get('platform','universal'),
          'created':time.time(),'files':records,'roles':roles,'sha256':production.digest(video),
          'report':report,'approved':False,'listened':False,'viewed':False,'ok':not report.get('errors')}
    production.atomic_json(Path(root)/'.studio/deliveries'/f'{ident}.json',data)
    return _public(root,out,data)


KEEP_ROLES=('video','cover','post')


def prune(root,out,ident):
    """Successful delivery keeps only the video, cover and upload text; the record drops the rest first."""
    path,data=_manifest(root,ident);removed=[]
    for role,name in list(data['roles'].items()):
        if role in KEEP_ROLES:continue
        del data['roles'][role];item=data['files'].pop(name,None)
        if item:removed.append(Path(item['path']).resolve())
    production.atomic_json(path,data)
    for target in removed:
        if output_layout.contains(out,target):target.unlink(missing_ok=True)
    return _public(root,out,data)


def _public(root,out,data):
    result={k:copy.deepcopy(data.get(k)) for k in ('id','slug','platform','created','sha256','report','approved','listened','viewed','ok')}
    roles=data.get('roles',{})
    valid=all(resolve(root,out,data['id'],name) is not None for name in roles.values())
    result['stale']=not valid
    if not valid:
        result.update(approved=False,listened=False,viewed=False,ok=False)
    else:
        for role,name in roles.items():result[role+'_url']=f'/studio-file/{data["id"]}/{urllib.parse.quote(name)}'
    return result


def list_outputs(root,out):
    result=[]
    for path in (Path(root)/'.studio/deliveries').glob('*.json'):
        try:
            _,data=_manifest(root,path.stem);result.append(_public(root,out,data))
        except (OSError,ValueError,KeyError,TypeError):continue
    return sorted(result,key=lambda d:d.get('created',0),reverse=True)[:30]


def approve(root,out,ident,sha256,listened,viewed):
    path,data=_manifest(root,ident)
    if any(resolve(root,out,ident,name) is None for name in data['roles'].values()):
        raise ValueError('Çıktı dosyaları değişmiş; güncel üretimi inceleyin.')
    video=resolve(root,out,ident,data['roles']['video'])
    if not video or sha256!=data.get('sha256') or production.digest(video)!=sha256:raise ValueError('Video değişmiş; yeni dosyayı inceleyin.')
    if type(listened) is not bool or type(viewed) is not bool or not listened or not viewed:raise ValueError('Onay için videoyu izlediğini ve sesi dinlediğini açıkça belirt.')
    if data.get('report',{}).get('errors'):raise ValueError('Teknik hatası olan çıktı onaylanamaz.')
    data.update(approved=True,listened=True,viewed=True,approved_at=time.time());production.atomic_json(path,data)
    return _public(root,out,data)


def publish(root,out,cfg,timed,video,clean,cover,report,folder):
    """Keep all prepared files until a rollback-safe replacement of the delivery set."""
    out=Path(out);out.mkdir(parents=True,exist_ok=True);folder=Path(folder)
    slug=cfg['slug'];platform=cfg.get('delivery',{}).get('platform','universal')
    if not re.fullmatch(r'\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*',slug):raise ValueError('Geçersiz çıktı adı.')
    import build
    srt,vtt=subtitles(timed)
    prepared={'video':Path(video),'cover':Path(cover)}
    if clean:prepared['clean']=Path(clean)
    import supporting
    post=build.post_text(supporting.attributed_post(cfg)) if isinstance(cfg.get('post'),dict) and 'tags' in cfg['post'] else cfg.get('title','')
    for role,text,suffix in [('srt',srt,'.srt'),('vtt',vtt,'.vtt'),('post',post,'-aciklama.txt'),
                             ('report',json.dumps(report,ensure_ascii=False,indent=2),'-kontrol.json')]:
        path=folder/(slug+suffix);path.write_text(text,encoding='utf-8');prepared[role]=path
    names={'video':slug+'.mp4','cover':slug+'-kapak.png','clean':slug+'-temiz.mp4',
           'srt':slug+'.srt','vtt':slug+'.vtt','post':slug+'-aciklama.txt','report':slug+'-kontrol.json'}
    package=folder/f'{slug}-{platform}-paket.zip'
    with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED) as archive:
        for role,path in prepared.items():archive.write(path,names[role])
        archive.writestr('platform.json',json.dumps({'platform':platform,'profile':PROFILES[platform],'voice_reused':True},ensure_ascii=False))
    prepared['package']=package;names['package']=package.name
    staged={};old={};installed=[]
    try:
        for role,path in prepared.items():
            target=output_layout.destination(out,names[role]);target.parent.mkdir(parents=True,exist_ok=True)
            pending=target.parent/('.'+uuid.uuid4().hex+'.part');shutil.copy2(path,pending);staged[role]=(target,pending)
            if target.is_symlink():raise ValueError('Çıktı yolu sembolik bağlantı olamaz.')
            if target.exists():
                backup=folder/('previous-'+names[role]);shutil.copy2(target,backup);old[role]=backup
        for role,(target,pending) in staged.items():os.replace(pending,target);installed.append(role)
        return register(root,out,cfg,{role:target for role,(target,_) in staged.items()},report)
    except BaseException:
        for role in reversed(installed):
            target=staged[role][0]
            if role in old:shutil.copy2(old[role],target)
            else:target.unlink(missing_ok=True)
        raise
    finally:
        for _,pending in staged.values():pending.unlink(missing_ok=True)
