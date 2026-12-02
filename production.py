"""One durable, restartable producer; stage artifacts are trusted only by hash."""
from __future__ import annotations
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import time
import urllib.request
import uuid

import check_scenes
import draft_store
import output_layout

PHASES=('voice','compose','check','encode','package')
PHASE_LABELS={'voice':'Ses','compose':'Sahne yerleşimi','check':'Görsel kontrol','encode':'Video oluşturma','package':'Dosyaları hazırlama'}
HEX32=re.compile(r'[0-9a-f]{32}')
HEX64=re.compile(r'[0-9a-f]{64}')


def atomic_json(path,data):
    draft_store._atomic(Path(path),json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2).encode('utf-8'))


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def _object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Yinelenen günlük alanı.')
        result[key]=value
    return result


def _json(path):
    if Path(path).stat().st_size>2_000_000:raise ValueError('Günlük boyutu geçersiz.')
    def invalid(value):raise ValueError('Sonlu olmayan günlük sayısı.')
    return json.loads(Path(path).read_text(encoding='utf-8'),object_pairs_hook=_object,parse_constant=invalid)


def _hex(value,pattern):
    return isinstance(value,str) and pattern.fullmatch(value) is not None


def _finite(value):
    return type(value) in (int,float) and math.isfinite(value) and value>=0


def _journal(data):
    if (not isinstance(data,dict) or not _hex(data.get('id'),HEX32)
        or not _hex(data.get('fingerprint'),HEX64) or data.get('state') not in ('running','done','error','cancelled','interrupted')
        or not isinstance(data.get('meta'),dict) or not _finite(data.get('created')) or not _finite(data.get('updated'))
        or type(data.get('voice_uncertain')) is not bool or type(data.get('cancel_requested')) is not bool
        or not _hex(data.get('voice_request_key'),HEX64)
        or ('phase' in data and data['phase'] not in PHASES)):
        raise ValueError('Üretim günlüğünün yapısı geçersiz.')
    steps=data.get('steps')
    if not isinstance(steps,dict) or set(steps)!=set(PHASES):raise ValueError('Üretim adımları geçersiz.')
    for step in steps.values():
        if (not isinstance(step,dict) or step.get('state') not in ('pending','running','done','error','cancelled','interrupted')
            or not isinstance(step.get('artifacts'),list)):
            raise ValueError('Üretim adımı geçersiz.')
        for artifact in step['artifacts']:
            if (not isinstance(artifact,dict) or not isinstance(artifact.get('path'),str) or not artifact['path']
                or not _hex(artifact.get('sha256'),HEX64)):
                raise ValueError('Üretim dosyası kaydı geçersiz.')
    return data


def _read(root):
    try:
        return _journal(_json(Path(root)/'.studio/job.json'))
    except FileNotFoundError:return {}
    except (OSError,ValueError) as exc:raise ValueError('Üretim günlüğü okunamıyor; otomatik yeni iş başlatılmadı.') from exc


def _requests(root):
    try:
        data=_json(Path(root)/'.studio/voice-requests.json')
        if (not isinstance(data,dict) or set(data)!={'version','uncertain'} or type(data['version']) is not int
            or data['version']!=1 or not isinstance(data['uncertain'],dict)):
            raise ValueError('Ses istek günlüğü geçersiz.')
        for key,row in data['uncertain'].items():
            if (not _hex(key,HEX64) or not isinstance(row,dict) or set(row)!={'job_id','started'}
                or not _hex(row.get('job_id'),HEX32) or not _finite(row.get('started'))):
                raise ValueError('Ses istek kaydı geçersiz.')
        return data
    except FileNotFoundError:return {'version':1,'uncertain':{}}
    except (OSError,ValueError) as exc:
        raise ValueError('Ses istek günlüğü okunamıyor; otomatik ücretli tekrar yapılmadı.') from exc


def _valid_cached_take(root,cfg,key):
    """Check exact-request cache files, rather than trusting a caller's cache hint."""
    folder=Path(root)/'.voice-cache'/key
    selected=cfg.get('voice_take')
    if selected is not None and not _hex(selected,HEX32):return False
    candidates=[folder/selected] if selected else list(folder.glob('*'))
    for take in candidates:
        try:
            if not _hex(take.name,HEX32) or not take.resolve().is_relative_to(folder.resolve()) or take.is_symlink():continue
            raw=take/'raw.mp3';words=take/'words.json';meta=take/'take.json'
            if any(p.is_symlink() for p in (raw,words,meta)) or not raw.is_file() or raw.stat().st_size==0:continue
            rows=_json(words)
            if not isinstance(_json(meta),dict) or not isinstance(rows,list) or not rows:continue
            last=-1.0
            for row in rows:
                # voice_cache writes words as {"w","s","e"} rows.
                if (not isinstance(row,dict) or set(row)!={'w','s','e'} or not isinstance(row['w'],str) or not row['w']
                    or not _finite(row['s']) or not _finite(row['e']) or row['e']<row['s'] or row['s']<last):
                    raise ValueError('Geçersiz kelime saatleri.')
                last=row['s']
            return True
        except (OSError,ValueError,TypeError):continue
    return False


def _lock(root):
    path=Path(root)/'.studio/production.lock';path.parent.mkdir(parents=True,exist_ok=True)
    stream=path.open('a+b')
    try:
        stream.seek(0)
        if not stream.read(1):stream.write(b'0');stream.flush()
        stream.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return stream
    except OSError:
        stream.close();raise ValueError('Başka bir üretim hâlâ çalışıyor.')


def _unlock(stream):
    try:
        stream.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            fcntl.flock(stream,fcntl.LOCK_UN)
    finally:stream.close()


def busy(root):
    try:stream=_lock(root)
    except ValueError:return True
    _unlock(stream);return False


def fingerprint(root,cfg):
    data=check_scenes.public_config(cfg)
    for scene in data.get('scenes',[]):
        for field in ('wt','start','dur','speech'):scene.pop(field,None)
    # The originally requested selection is part of the input, resolved timings are not.
    h=hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,allow_nan=False).encode())
    root=Path(root).resolve()
    files=set()
    # Source/runtime inputs only: never generated voice, compositions or whole caches.
    for pattern in ('*.py','app/*.py','worlds/*.py','tools/*.mjs','tools/*.js','tools/*.py',
                    'assets/fonts/*.woff','assets/fonts/*.woff2','assets/fonts/*.ttf',
                    'assets/vendor/*.js','assets/vendor/*.css','assets/sfx/*.mp3','assets/sfx/*.wav'):
        files.update(root.glob(pattern))
    for name in ('package.json','package-lock.json','npm-shrinkwrap.json','yarn.lock','pnpm-lock.yaml',
                 'bun.lock','bun.lockb','hyperframes.json'):
        files.add(root/name)
    music=data.get('music')
    if isinstance(music,dict) and music.get('id'):
        ident=music['id']
        if not isinstance(ident,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,200}',ident):
            raise ValueError('Müzik kimliği geçersiz.')
        files.add(root/'assets/music'/f'{ident}.mp3')
    if data.get('bg') is not False:
        import bgart
        for scene in data.get('scenes',[]):
            query=scene.get('bg')
            if isinstance(query,str) and query.strip():
                slug=bgart.query_slug(query)
                if slug:files.update((root/'assets/bg').glob(f'{slug}-*.png'))
    for path in sorted(files):
        if not path.resolve().is_relative_to(root):raise ValueError('Üretim girdisi proje dışında.')
        record=[path.relative_to(root).as_posix(),digest(path) if path.is_file() else 'missing']
        h.update(json.dumps(record,ensure_ascii=False,separators=(',',':')).encode())
    for scene in data.get('scenes',[]):
        src=scene.get('support',{}).get('src')
        if src:
            path=(root/src).resolve()
            if not path.is_relative_to((root/'assets').resolve()) or not path.is_file():raise ValueError('Destek dosyası bulunamadı.')
            h.update(src.encode());h.update(digest(path).encode())
    ambience=data.get('sound_design',{}).get('ambience',{}).get('src')
    if ambience:
        path=(root/ambience).resolve()
        if not path.is_relative_to((root/'assets').resolve()) or not path.is_file():raise ValueError('Ambiyans dosyası bulunamadı.')
        h.update(ambience.encode());h.update(digest(path).encode())
    return h.hexdigest()


class Cancelled(Exception):pass


def _failure_message(phase,error):
    # Persist a useful bounded explanation, never arbitrary provider errors or credentials.
    if phase=='check' and 'text_occluded' in str(error):
        return 'Başlık veya altyazı başka bir öğeyle örtüşüyor. Yerleşimi düzeltip kaldığı yerden sürdürebilirsin; hazırlanan ses korunuyor.'
    label=PHASE_LABELS.get(phase,'Üretim')
    return f'{label} adımı tamamlanamadı. Ayrıntılar iş günlüğünde; başarılı aşamalar korundu.'


class Run:
    def __init__(self,root,cfg,*,out,cached=False):
        self.root=Path(root).resolve();self.out=Path(out).resolve();self.cfg=copy.deepcopy(cfg)
        self.key=fingerprint(self.root,cfg);self.cached=cached;self.stream=None;self.data={}
        import build,voice_cache
        self.voice_key=voice_cache.request_key(build.voice_request(cfg))

    def __enter__(self):
        self.stream=_lock(self.root)
        try:
            old=_read(self.root)
            self.requests=_requests(self.root)
            # Migrate the previous single-job uncertainty before another job replaces it.
            if old.get('voice_uncertain'):
                self.requests['uncertain'].setdefault(old['voice_request_key'],
                    {'job_id':old['id'],'started':old['updated']})
                self._save_requests()
            matching=old.get('fingerprint')==self.key
            if self.voice_key in self.requests['uncertain']:
                if not _valid_cached_take(self.root,self.cfg,self.voice_key):
                    raise ValueError('Önceki ses isteğinin sonucu belirsiz. Mevcut kaydı kontrol et veya açıkça yeni okuma üret; otomatik ücretli tekrar yapılmadı.')
                del self.requests['uncertain'][self.voice_key]
                self._save_requests()
            self.data=old if matching else {'id':uuid.uuid4().hex,'slug':self.cfg.get('slug'),'fingerprint':self.key,
                'steps':{p:{'state':'pending','artifacts':[]} for p in PHASES},'created':time.time(),'meta':{},'voice_request_key':self.voice_key}
            self.data.update(state='running',message='',cancel_requested=False,voice_uncertain=False)
            self.folder=self.root/'.studio/work'/self.data['id'];self.folder.mkdir(parents=True,exist_ok=True)
            (self.root/'.studio'/('cancel-'+self.data['id'])).unlink(missing_ok=True)
            self._save();return self
        except BaseException:
            _unlock(self.stream);self.stream=None;raise

    def _save(self):
        self.data['updated']=time.time();atomic_json(self.root/'.studio/job.json',self.data)

    def _save_requests(self):
        atomic_json(self.root/'.studio/voice-requests.json',self.requests)

    def begin(self,phase,*,spend_possible=False):
        if phase not in PHASES:raise ValueError('Geçersiz üretim adımı.')
        self.check_cancel();self.data['phase']=phase
        self.data['steps'][phase]['state']='running'
        for later in PHASES[PHASES.index(phase)+1:]:self.data['steps'][later]={'state':'pending','artifacts':[]}
        self.data['voice_uncertain']=phase=='voice' and spend_possible
        if self.data['voice_uncertain']:
            # Persist before entering provider code. Interrupted writes fail conservatively.
            self.requests['uncertain'][self.voice_key]={'job_id':self.data['id'],'started':time.time()}
            self._save_requests()
        self._save()

    def complete(self,phase,paths=(),meta=None):
        if phase not in PHASES:raise ValueError('Geçersiz üretim adımı.')
        artifacts=[]
        for path in paths:
            path=Path(path).resolve()
            if not (path.is_relative_to(self.root) or output_layout.contains(self.out,path)) or not path.is_file():
                raise ValueError('Üretim dosyası beklenen klasörde değil.')
            if phase=='voice' and path.stat().st_size==0:
                raise ValueError('Başarılı ses adımı boş dosya içeremez.')
            artifacts.append({'path':str(path),'sha256':digest(path)})
        if phase=='voice' and not artifacts:
            raise ValueError('Başarılı ses adımı doğrulanmış dosya gerektirir.')
        self.data['steps'][phase]={'state':'done','artifacts':artifacts}
        if meta:self.data['meta'].update(meta)
        if phase=='voice':
            self.data['voice_uncertain']=False
        self._save()
        if phase=='voice':
            self.requests['uncertain'].pop(self.voice_key,None);self._save_requests()
        self.check_cancel()

    def valid(self,phase):
        step=self.data.get('steps',{}).get(phase,{})
        if step.get('state')!='done':return False
        for item in step.get('artifacts',[]):
            try:
                path=Path(item['path']).resolve()
                if not (path.is_relative_to(self.root) or output_layout.contains(self.out,path)) or digest(path)!=item['sha256']:return False
            except (OSError,KeyError,ValueError):return False
        return True

    def check_cancel(self):
        if (self.root/'.studio'/('cancel-'+self.data['id'])).is_file():
            self.data['cancel_requested']=True;self.data['state']='cancelled';self._save()
            raise Cancelled('Üretim adım sınırında durduruldu; tamamlanan kayıtlar korundu.')

    def finish(self):
        self.check_cancel();self.data.update(state='done',phase='package',message='Üretim ve çıktı denetimi tamamlandı.');self._save()

    def tidy(self,paths):
        """Success only: the package checkpoint names the kept files, then the work folder goes."""
        if self.data.get('state')!='done':raise ValueError('Yalnız tamamlanan üretim temizlenir.')
        self.data['steps']['package']={'state':'done','artifacts':[{'path':str(Path(p).resolve()),'sha256':digest(p)} for p in paths]}
        self._save();shutil.rmtree(self.folder,ignore_errors=True)

    def __exit__(self,kind,error,tb):
        try:
            if kind is not None:
                self.data['state']='cancelled' if kind is Cancelled else 'error'
                self.data['message']='İptal edildi; başarılı aşamalar korundu.' if kind is Cancelled else _failure_message(self.data.get('phase'),error)
            elif self.data.get('state') not in ('done','cancelled'):
                self.data['state']='interrupted'
            if self.data.get('state') in ('error','cancelled','interrupted'):
                for step in self.data.get('steps',{}).values():
                    if step.get('state')=='running':step['state']=self.data['state']
            self._save()
        finally:
            if self.stream:_unlock(self.stream);self.stream=None


def status(root):
    try:data=_read(root);requests=_requests(root)
    except ValueError as exc:return {'state':'error','steps':[],'can_resume':False,'message':str(exc)}
    if not data:return {'state':'idle','steps':[],'can_resume':False,'message':''}
    active=busy(root);state=data.get('state','idle')
    if state=='running' and not active:state='interrupted'
    if active and (Path(root)/'.studio'/('cancel-'+str(data.get('id')))).is_file():state='cancel_requested'
    uncertain=data.get('voice_uncertain',False) or data.get('voice_request_key') in requests['uncertain']
    return {'id':data.get('id'),'slug':data.get('slug'),'state':state,'phase':data.get('phase'),
        # Old journals left a running step behind after failure/process loss. Project
        # terminal state truthfully without mutating their durable checkpoint on read.
        'steps':[{'id':p,'state':state if state in ('error','cancelled','interrupted') and data.get('steps',{}).get(p,{}).get('state')=='running'
                  else data.get('steps',{}).get(p,{}).get('state','pending')} for p in PHASES],
        'can_resume':not active and state in ('interrupted','cancelled','error') and not uncertain,
        'message':'Önceki ses isteğinin sonucu belirsiz; otomatik tekrar yapılmayacak.' if uncertain else data.get('message','')}


def cancel(root):
    # A separate flag avoids racing the producer's atomic job updates.
    data=_read(root)
    if not data or data.get('state')=='done' or not busy(root):return {'ok':False,'message':'Çalışan üretim yok.'}
    draft_store._atomic(Path(root)/'.studio'/('cancel-'+data['id']),b'cancel')
    return {'ok':True,'message':'İptal istendi; mevcut adım tamamlandığında duracak.'}


def cost(root,cfg):
    import build,voice_cache
    quota={'state':'unknown','remaining':None,'limit':None,'used':None,'message':'Kota henüz sorgulanmadı.'}
    if not isinstance(cfg,dict):cfg={}
    try:
        request=build.voice_request(cfg);takes=voice_cache.list_takes(Path(root)/'.voice-cache',request)
        selected=cfg.get('voice_take');ids={t['id'] for t in takes}
        cached=selected in ids if selected else bool(takes)
        return {'characters':len(request.get('text','')),'request_key':voice_cache.request_key(request),
            'cached':cached,'take_count':len(takes),'selected_take':selected,
            'will_generate':not cached,'quota':quota}
    except (ValueError,TypeError,KeyError):
        return {'characters':0,'request_key':None,'cached':False,'take_count':0,'selected_take':None,'will_generate':False,'quota':quota}


def quota(key):
    unknown={'state':'unknown','remaining':None,'limit':None,'used':None,'message':'Sağlayıcı kotası alınamadı.'}
    if not key:return unknown
    request=urllib.request.Request('https://api.elevenlabs.io/v1/user/subscription',headers={'xi-api-key':key})
    try:
        with urllib.request.urlopen(request,timeout=15) as response:data=json.load(response)
        used,limit=data.get('character_count'),data.get('character_limit')
        if type(used) is not int or type(limit) is not int or used<0 or limit<0:return unknown
        return {'state':'known','used':used,'limit':limit,'remaining':max(0,limit-used),'message':'Sağlayıcının bildirdiği karakter kotası.'}
    except (OSError,ValueError):return unknown


def preflight(root,out):
    checks=[]
    for tool in ('python','node','npx','ffmpeg','ffprobe','git'):
        found=sys.executable if tool=='python' else shutil.which(tool)  # Mac'te yalnız python3 olabilir; uygulama sys.executable kullanır
        checks.append({'id':tool,'label':tool,'state':'pass' if found else 'fail','message':'Hazır.' if found else 'Kurulumda bulunamadı.'})
    for name,path in [('project',Path(root)),('output',Path(out))]:
        try:
            parent=path
            while not parent.is_dir() and parent!=parent.parent:parent=parent.parent
            probe=parent/('.komur-check-'+uuid.uuid4().hex);probe.write_bytes(b'');probe.unlink()
            checks.append({'id':name,'label':'Proje klasörü' if name=='project' else 'Çıktı klasörü','state':'pass','message':'Yazılabilir.' if path.exists() else 'Üst klasör yazılabilir; çıktı klasörü üretimde oluşturulur.'})
        except OSError:checks.append({'id':name,'label':name,'state':'fail','message':'Klasöre yazılamıyor.'})
    env=(Path(root)/'.env').is_file() or bool(os.environ.get('ELEVENLABS_API_KEY'))
    checks.append({'id':'voice','label':'Ses bağlantısı','state':'pass' if env else 'warn','message':'Yerel anahtar tanımı var; geçerliliği bu denetimde sorgulanmadı.' if env else 'Yerel ses anahtarı yok; saklanan kayıtlar kullanılabilir.'})
    return {'ok':not any(c['state']=='fail' for c in checks),'checks':checks,'checked_at':time.time()}
