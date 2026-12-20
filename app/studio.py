"""Concrete studio actions coordinated by the existing Pipeline lock."""

import channel
import delivery
import production
import voice_cache
import youtube_analytics


def snapshot(pipe,draft):
    errors=[]
    def read(function,fallback):
        try:return function()
        except (OSError,ValueError,TypeError,KeyError) as exc:
            errors.append(str(exc));return fallback
    if not hasattr(pipe,'_studio_preflight'):pipe._studio_preflight=production.preflight(pipe.root,pipe.out_dir())
    cost=production.cost(pipe.root,draft or {})
    return {'profile':read(lambda:channel.profile(pipe.root),{}),
        'episodes':read(lambda:channel.episodes(pipe.root),[]),'job':production.status(pipe.root),
        'preflight':pipe._studio_preflight,'cost':cost,'youtube':read(lambda:youtube_analytics.status(pipe.root),{'connected':False}),
        'media':read(lambda:__import__('media_store').library(pipe.root),[]),
        'outputs':read(lambda:delivery.list_outputs(pipe.root,pipe.out_dir()),[]),'errors':errors}


def action(pipe,name,data,*,port=8765):
    if name=='cancel':
        try:return production.cancel(pipe.root)
        except (OSError,ValueError) as exc:return {'ok':False,'message':str(exc)}
    if name=='resume':
        status=production.status(pipe.root)
        if status['state'] not in ('interrupted','cancelled','error'):return {'ok':False,'message':'Devam edilecek kesilmiş iş yok.'}
        return {'ok':pipe.start_render(),'message':'Eşleşen tamamlanmış adımlar yeniden kullanılacak.'}
    if not pipe.lock.acquire(blocking=False):return {'ok':False,'message':'meşgul'}
    try:
        if production.busy(pipe.root):return {'ok':False,'message':'meşgul'}
        if name=='profile':
            favourite=data.get('favourite')
            if favourite:
                cfg=pipe._status.get('draft') or {};cost=production.cost(pipe.root,cfg)
                takes=voice_cache.list_takes(pipe.root/'.voice-cache',__import__('build').voice_request(cfg))
                if (not isinstance(favourite,dict) or favourite.get('request_key')!=cost['request_key']
                        or favourite.get('id') not in {t['id'] for t in takes}):
                    raise ValueError('Favori kayıt bu taslağın mevcut sesleriyle eşleşmiyor.')
            return {'ok':True,'profile':channel.save_profile(pipe.root,data),'message':'Kanal rehberi kaydedildi.'}
        if name=='preflight':
            pipe._studio_preflight=production.preflight(pipe.root,pipe.out_dir())
            return {'ok':True,**pipe._studio_preflight,'message':'Başlangıç denetimi tamamlandı.'}
        if name=='youtube-config':return youtube_analytics.configure(pipe.root,data.get('client'))
        redirect=f'http://127.0.0.1:{port}/oauth/youtube/callback'
        if name=='youtube-auth':return youtube_analytics.begin_auth(pipe.root,redirect)
        if name=='youtube-callback':return youtube_analytics.complete_auth(pipe.root,data,redirect)
        if name in ('youtube-sync','analytics-import'):
            mapping=data.get('mapping',{});start=data.get('start');end=data.get('end')
            if name=='youtube-sync':return youtube_analytics.sync(pipe.root,start,end,mapping)
            return youtube_analytics.import_csv(pipe.root,data.get('text',''),mapping,start,end)
        if name=='approve-output':return {'ok':True,**delivery.approve(pipe.root,pipe.out_dir(),data.get('id'),data.get('sha256'),data.get('listened'),data.get('viewed'))}
        if name=='backup':
            import project_archive
            result=project_archive.create(pipe.root,pipe.out_dir(),draft_path=pipe.draft_dir/'scenes.json')
            return {'ok':True,'id':result['id'],'filename':result['filename'],'files':result['files'],'url':f'/backup/{result["id"]}.zip'}
        if name=='restore-backup':
            import project_archive
            result=project_archive.restore(pipe.root,pipe.out_dir(),data.get('id'))
            if result.get('ok'):
                pipe._status.update(draft=pipe._read_active_draft(),
                                    state='ready',video=None,errors=[],warnings=[],message='Yedek geri yüklendi.')
                idea=pipe.draft_dir/'idea.txt'
                pipe.last_idea=idea.read_text(encoding='utf-8') if idea.is_file() else ''
                pipe._preview_path=None;pipe._status['preview']={'state':'idle','version':0,'message':''}
            return result
        return {'ok':False,'message':'Bilinmeyen stüdyo işlemi.'}
    except (OSError,ValueError,TypeError,KeyError) as exc:return {'ok':False,'message':str(exc)}
    finally:pipe.lock.release()


def stage_backup(pipe,data):
    if not pipe.lock.acquire(blocking=False):return {'ok':False,'message':'meşgul'}
    try:
        if production.busy(pipe.root):return {'ok':False,'message':'meşgul'}
        import project_archive
        return {'ok':True,**project_archive.stage(pipe.root,data)}
    except (OSError,ValueError) as exc:return {'ok':False,'message':str(exc)}
    finally:pipe.lock.release()
