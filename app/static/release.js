/* Persistent studio tools. No external request runs until a user chooses an action. */
(() => {
  let profileDirty = false, voiceProfileDirty = false, reviewDirty = false;
  let reviewScope = '', releaseKeys = {}, frames = [], frameDraft = '';
  let actionBusy = false, stagedBackup = null;
  const studio = () => st?.studio || {};
  const busy = () => actionBusy || uploading || pending > 0 || BUSY.includes(st?.state) || st?.preview?.state === 'running' || st?.ideas?.state==='running' || st?.assistant?.state==='running' || ['running','cancel_requested'].includes(studio().job?.state);
  const node = (tag, text, className) => {const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(className)n.className=className;return n;};
  const put = (id,text) => {$(id).textContent=text;};
  const unchanged = (name,value) => {const key=JSON.stringify(value);if(releaseKeys[name]===key)return true;releaseKeys[name]=key;return false;};
  function localURL(value) {if(!value)return null;try{const u=new URL(value,location.origin);return u.origin===location.origin && ['http:','https:'].includes(u.protocol)?u.href:null;}catch(_){return null;}}
  function downloadLink(parent,label,url){const safe=localURL(url);if(!safe)return;const a=node('a',label,'button ghost');a.href=safe;a.download='';parent.append(a);}
  function empty(id,text){const box=$(id);box.replaceChildren(node('p',text,'release-empty'));}
  function lines(parent,rows,kind='sub'){for(const row of rows||[]){parent.append(node('p',typeof row==='string'?row:row.message||row.label||JSON.stringify(row),kind));}}
  async function action(name,body={},messageId){
    if(actionBusy)return null;
    actionBusy=true;updateButtons();
    if(messageId)put(messageId,'İşlem sürüyor…');
    try{const res=await api('/api/studio/'+name,body);if(!res.ok)throw new Error(res.message||(res.errors||[]).join('\n')||'İşlem tamamlanamadı.');if(messageId)put(messageId,res.message||'Kaydedildi.');return res;}
    catch(e){if(messageId)put(messageId,e.message);notify(e.message);return null;}
    finally{actionBusy=false;await poll();updateButtons();}
  }
  window.updateReleaseButtons=()=>{
    if(['running','cancel_requested'].includes(studio().job?.state))['btnWrite','btnRewrite','btnRender','btnSave','btnPreview','btnNewTake','btnVisualPreview','btnAddScene','btnMetric'].forEach(id=>$(id).disabled=true);
    document.querySelectorAll('.release-action, #btnBackup, #btnYouTubeAuth, #btnYouTubeSync, #btnLibraryUpload, #btnRestoreBackup').forEach(b=>b.disabled=busy());
    $('btnYouTubeSync').disabled=busy()||!studio().youtube?.connected;
    $('btnCancelJob').disabled=actionBusy||studio().job?.state==='cancel_requested';
    $('btnResumeJob').disabled=busy()||edited||!studio().job?.can_resume;
    document.querySelectorAll('[data-approve]').forEach(b=>b.disabled=busy()||edited||!b.closest('.release-item').querySelector('[data-viewed]')?.checked);
    $('btnApproveTake') && ($('btnApproveTake').disabled=busy()||edited||!$('reviewTake')?.value||!studio().cost?.request_key);
  };
  ['profileName','profileIdentity','profilePersonality'].forEach(id=>$(id).oninput=()=>{profileDirty=true;put('profileMessage','Rehberde kaydedilmemiş düzenlemeler var.');});
  $('profileVoice').oninput=()=>{voiceProfileDirty=true;};
  $('btnProfile').onclick=async()=>{const res=await action('profile',{name:$('profileName').value,identity:$('profileIdentity').value,personality:$('profilePersonality').value},'profileMessage');if(res){profileDirty=false;renderProfile();}};
  $('btnVoiceProfile').onclick=async()=>{const res=await action('profile',{voice_notes:$('profileVoice').value},'profileMessage');if(res){voiceProfileDirty=false;renderProfile();notify('Ses rehberi kaydedildi.',false);}};
  function renderProfile(){const p=studio().profile||{};if(!profileDirty){$('profileName').value=p.name||'';$('profileIdentity').value=p.identity||'';$('profilePersonality').value=p.personality||'';}if(!voiceProfileDirty)$('profileVoice').value=p.voice_notes||'';renderTakeReview();}
  function renderTakeReview(){
    const p=studio().profile||{},c=studio().cost||{},takes=st?.preview?.takes||[];
    const scope=JSON.stringify([c.request_key,takes.map(t=>t.id)]);
    if(reviewDirty&&scope===reviewScope)return;
    if(unchanged('review',[p,c.request_key,takes,edited,scope]))return;
    reviewScope=scope;reviewDirty=false;
    const box=$('takeReview');box.replaceChildren();
    const same=p.favourite?.request_key===c.request_key;
    if(p.favourite){const text=node('p',(same?'Bu metnin favorisi: ':'Önceki metnin favorisi: ')+(p.favourite.id||'')+(p.listened?' · kullanıcı dinledi':' · dinleme onayı yok'),'sub');box.append(text);}
    if(!takes.length){box.append(node('p','Bu metin için kayıt yok. Dinleme notu eklemek için önce bir okuma hazırla.','sub'));return;}
    const wrap=node('div',undefined,'take-review-controls');const label=node('label','Not yazılacak okuma');label.htmlFor='reviewTake';const select=node('select');select.id='reviewTake';for(const t of takes){const o=node('option',t.label||t.id);o.value=t.id;select.append(o);}select.value=same&&takes.some(t=>t.id===p.favourite.id)?p.favourite.id:(draft?.voice_take||c.selected_take||takes.at(-1).id);
    const checkLabel=node('label',undefined,'check-label');const check=node('input');check.type='checkbox';check.id='reviewListened';check.checked=!!(same&&select.value===p.favourite.id&&p.listened);checkLabel.append(check,node('span','Bu okumayı kendim dinledim'));
    const noteLabel=node('label','Dinleme notu');noteLabel.htmlFor='reviewNotes';const notes=node('textarea');notes.id='reviewNotes';notes.rows=3;notes.maxLength=2000;notes.value=same?p.favourite_notes||'':'';
    const button=node('button','Favori ve dinleme notunu kaydet','ghost release-action');button.id='btnApproveTake';button.onclick=async()=>{if(edited){notify('Önce güncel taslağı kaydet.');return;}const res=await action('profile',{favourite:{request_key:c.request_key,id:select.value},listened:check.checked,favourite_notes:notes.value});if(res){reviewDirty=false;releaseKeys.review='';renderTakeReview();notify('Bu metne ait favori ve dinleme notu kaydedildi.',false);}};
    select.onchange=()=>{reviewDirty=true;check.checked=!!(same&&select.value===p.favourite.id&&p.listened);notes.value=same&&select.value===p.favourite.id?p.favourite_notes||'':'';};check.onchange=notes.oninput=()=>{reviewDirty=true;};
    wrap.append(label,select,checkLabel,noteLabel,notes,button);box.append(wrap);if(edited)box.append(node('p','Metin veya okuma ayarlarını değiştirdin. Geçerli kayda not eklemek için taslağı kaydet.','sub'));
  }
  function renderEpisodes(){const raw=studio().episodes||[];const rows=Array.isArray(raw)?raw:raw.episodes||raw.items||[];if(unchanged('episodes',rows))return;const box=$('episodeList');box.replaceChildren();if(!rows.length)return empty('episodeList','Henüz tamamlanmış bölüm hafızası yok.');for(const e of rows.slice(-12).reverse()){const card=node('article',undefined,'release-item');card.append(node('h3',e.title||e.slug||'Bölüm'));for(const [label,values] of [['Nesneler',e.props||e.objects],['Olaylar',e.events],['Bağlam',e.summary||e.context]]){if(values)card.append(node('p',label+': '+(Array.isArray(values)?values.map(v=>typeof v==='string'?v:JSON.stringify(v)).join(' · '):String(values))));}box.append(card);}}
  function renderVoiceCache(){
    const cache=studio().cost||{}, box=$('costSummary');
    box.replaceChildren();
    for (const [value,label] of [[cache.cached?'Hazır':cache.will_generate?'Yeni okuma gerekli':'Henüz bilinmiyor','yerel kayıt'],[cache.take_count??'—','uygun okuma']]) {
      const span=node('span');span.append(node('strong',String(value)),node('span',label));box.append(span);
    }
    if(edited)box.append(node('p','Görünen kayıtlar son kaydedilen taslağa ait.','sub'));
  }
  window.renderStoryboard=(rows)=>{frames=rows;frameDraft=JSON.stringify(draft);const box=$('storyboard');box.dataset.stale='false';box.replaceChildren();put('storyboardHint',rows.length?rows.length+' gerçek prova karesi · sessiz, tahmini zamanlar':'Bu önizleme sahne kareleri içermiyor. Yeniden oluşturabilirsin.');for(const f of rows){const card=node('article',undefined,'storyboard-card');const safe=localURL(f.url);if(safe){const portrait=node('div',undefined,'storyboard-frame');const iframe=node('iframe');iframe.src=safe;iframe.title=(Number(f.index)+1)+'. sahne sessiz prova karesi';iframe.loading='lazy';iframe.tabIndex=-1;portrait.append(iframe);card.append(portrait);}const copy=node('div',undefined,'storyboard-copy');copy.append(node('strong',String(Number(f.index)+1).padStart(2,'0')+' / '+(f.id||'sahne')),node('p',f.text||''),node('small','Eylem: '+(typeof f.action==='object'?JSON.stringify(f.action):f.action||'Belirtilmedi')));const b=node('button','Sahneyi düzenle','ghost');b.onclick=()=>{selectedScene=Number(f.index)||0;setArea('story');renderScenes();$('scenes').scrollIntoView({block:'start',behavior:'smooth'});$('scenes').querySelector('input,textarea,select')?.focus({preventScroll:true});};copy.append(b);card.append(copy);box.append(card);}};
  function renderMedia(){const rows=studio().media||[];if(unchanged('media',rows))return;const box=$('mediaLibrary');box.replaceChildren();if(!rows.length)return empty('mediaLibrary','Kütüphaneye henüz yerel medya eklenmedi.');for(const m of rows){const card=node('article',undefined,'release-item');card.append(node('h3',m.name||m.path||'Medya'),node('p',[m.kind||'medya','Kaynak: '+(m.source||'bilinmiyor'),'Lisans: '+(m.license||'bilinmiyor'),m.credit&&'Kredi: '+m.credit].filter(Boolean).join(' · ')));if(['audio','sound'].includes(m.kind)){const url=localURL(m.url||('/asset/'+encodeURIComponent((m.path||m.name||'').split(/[\\/]/).at(-1))));if(url){const a=node('audio');a.src=url;a.controls=true;a.preload='none';a.setAttribute('aria-label',m.name||'Yerel ses');card.append(a);}}box.append(card);}}
  $('btnLibraryUpload').onclick=async()=>{const file=$('libraryFile').files[0];if(!file){put('libraryMessage','Önce bir dosya seç.');return;}if(file.size>50*1024*1024){put('libraryMessage','En fazla 50 MB dosya seç.');return;}uploading=true;statusEpoch++;updateButtons();put('libraryMessage','Medya kütüphaneye aktarılıyor…');try{const query=new URLSearchParams({name:file.name,source:$('librarySource').value,license:$('libraryLicense').value,credit:$('libraryCredit').value});const r=await fetch('/api/assets?'+query,{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});const data=await r.json();if(!r.ok||!data.ok)throw new Error(data.message||'Medya eklenemedi.');put('libraryMessage','Medya ve kaynak bilgisi kaydedildi.');$('libraryFile').value='';}catch(e){put('libraryMessage',e.message);}finally{uploading=false;await poll();if(draft){renderMusic();renderScenes();}updateButtons();}};
  $('platformProfile').onchange=$('cleanExport').onchange=()=>{if(!draft)return;draft.delivery={...(draft.delivery||{}),platform:$('platformProfile').value,clean:$('cleanExport').checked,subtitles:true};dirty();};
  function renderJob(){
    const j=studio().job||{},labels={voice:'Ses',compose:'Sahne yerleşimi',check:'Görsel kontrol',encode:'Video oluşturma',package:'Dosyaları hazırlama'};
    const states={pending:'Bekliyor',running:'Sürüyor',done:'Tamamlandı',error:'Durduruldu',cancelled:'İptal edildi',interrupted:'Kesildi'};
    const stopped=['interrupted','cancelled','error'].includes(j.state);
    const phaseText=j.phase?' · '+(labels[j.phase]||j.phase)+(stopped?' · durduruldu':''):'';
    put('jobProgress',j.steps?.length?j.steps.filter(s=>s.state==='done').length+'/'+j.steps.length+' adım'+phaseText:'');
    $('btnCancelJob').classList.toggle('hidden',!['running','cancel_requested'].includes(j.state));
    $('btnResumeJob').classList.toggle('hidden',!j.can_resume);
    $('btnCancelJob').textContent=j.state==='cancel_requested'?'Aşama sonunda duracak':'İşi iptal et';
    // The live pipeline has the precise failure. A generic checkpoint message must
    // not hide it; after a restart the durable message remains a useful fallback.
    if(stopped&&j.message&&!st.message)put('message',j.message);
    if(j.steps?.length){
      $('btnJobLog').disabled=false;
      const progress=j.steps.map(s=>(s.state==='done'?'✓ ':s.state==='running'?'→ ':s.state==='error'?'✕ ':'· ')+(labels[s.id]||s.id)+' · '+(states[s.state]||s.state)).join('\n');
      $('log').textContent+=(($('log').textContent?'\n\n':'')+'Kalıcı üretim işi\n'+progress);
    }
  }
  $('btnCancelJob').onclick=()=>action('cancel',{});
  $('btnResumeJob').onclick=()=>{if(edited){notify('Devam etmeden önce güncel taslağı kaydet.');return;}action('resume',{});};
  function renderPreflight(){const p=studio().preflight||{};if(unchanged('preflight',p))return;const box=$('preflightReport');box.replaceChildren();if(!p.checks?.length)return empty('preflightReport','Denetim henüz çalıştırılmadı.');for(const c of p.checks){const item=node('div',undefined,'release-item');item.append(node('strong',(c.state==='pass'?'✓ ':c.state==='fail'?'✕ ':'↗ ')+(c.label||c.id),c.state==='fail'?'err':c.state==='warn'?'warn':''));if(c.message)item.append(node('p',c.message));box.append(item);}}
  $('btnPreflight').onclick=()=>action('preflight',{});
  function renderOutputs(){const rows=studio().outputs||[];if(unchanged('outputs',rows))return;const box=$('outputReport');box.replaceChildren();if(!rows.length)return empty('outputReport','Henüz denetlenmiş üretim çıktısı yok. Video üretildiğinde gerçek MP4 kontrolleri ve dosyaları görünür.');for(const o of rows){const card=node('article',undefined,'release-item');card.append(node('h3',(o.slug||'Video')+' · '+(o.platform||'Tüm platformlar')));const errors=o.report?.errors||[],warnings=o.report?.warnings||[];card.append(node('p',o.stale?'Bu kayıt eski: çıktı dosyaları değişmiş veya eksik. Güncel üretimi kullan.':errors.length?'Teknik kontrol: '+errors.length+' hata':o.report?'Teknik kontroller tamamlandı':'Teknik rapor bekleniyor',errors.length?'status-line err':'status-line'));lines(card,errors,'err');lines(card,warnings,'warn');card.append(node('p',o.approved?'Bu dosya kullanıcı tarafından onaylandı.':'Kullanıcı incelemesi bekliyor. Teknik kontrol, doğallık veya başarı onayı değildir.',o.approved?'status-line':'sub'));if(o.sha256)card.append(node('div','SHA-256: '+o.sha256,'output-hash'));const row=node('div',undefined,'row');for(const [label,url] of [['Altyazılı MP4',o.video_url],['Temiz MP4',o.clean_url],['Kapak',o.cover_url],['Yayın paketi',o.package_url],['SRT',o.srt_url],['VTT',o.vtt_url]])downloadLink(row,label,url);card.append(row);if(!o.approved&&!o.stale&&o.ok){const watched=node('label',undefined,'check-label'),view=node('input');view.type='checkbox';view.dataset.viewed='';watched.append(view,node('span','Bu çıktı dosyasını izledim'));const heard=node('label',undefined,'check-label'),listen=node('input');listen.type='checkbox';heard.append(listen,node('span','Bu çıktı dosyasının sesini dinledim'));const button=node('button','İncelediğim çıktıyı onayla','ghost');button.dataset.approve=o.id;button.disabled=true;view.onchange=()=>updateReleaseButtons();button.onclick=async()=>{if(!view.checked||!listen.checked){notify('Çıktıyı onaylamadan önce izlediğini ve dinlediğini işaretle.');return;}await action('approve-output',{id:o.id,sha256:o.sha256,viewed:true,listened:true});};card.append(watched,heard,button);}box.append(card);}}
  function mapping(){const rows=$('youtubeMapping').value.split('\n').map(x=>x.trim()).filter(Boolean),map={};for(const row of rows){const i=row.indexOf('=');if(i<1||!row.slice(i+1).trim())throw new Error('Her eşlemeyi video_kimliği = taslak-adı biçiminde yaz.');const id=row.slice(0,i).trim();if(!/^[\w-]{11}$/.test(id))throw new Error('YouTube video kimliği 11 karakter olmalı: '+id);if(Object.hasOwn(map,id))throw new Error('Aynı video birden fazla eşlenemez.');Object.defineProperty(map,id,{value:row.slice(i+1).trim(),enumerable:true});}return map;}
  function period(){const start=$('youtubeStart').value,end=$('youtubeEnd').value;if(!start||!end||start>end)throw new Error('Geçerli bir başlangıç ve bitiş tarihi seç.');return {start,end,mapping:mapping()};}
  function renderYouTube(){const y=studio().youtube||{};put('youtubeStatus',(y.connected?'Bağlı · salt okunur':y.configured?'İstemci hazır · Google bağlantısı bekliyor':'Bağlantısız · OAuth istemcisi gerekli')+(y.message?' · '+y.message:'')+(y.last_sync?' · Son ölçüm: '+(typeof y.last_sync==='string'?y.last_sync:JSON.stringify(y.last_sync)):''));}
  $('btnYouTubeConfig').onclick=async()=>{const f=$('youtubeClient').files[0];if(!f){put('youtubeMessage','Google OAuth istemci JSON dosyasını seç.');return;}try{if(f.size>64000)throw new Error('İstemci dosyası çok büyük.');const client=JSON.parse(await f.text());const res=await action('youtube-config',{client},'youtubeMessage');if(res)$('youtubeClient').value='';}catch(e){put('youtubeMessage',e.message);}};
  $('btnYouTubeAuth').onclick=async()=>{const res=await action('youtube-auth',{},'youtubeMessage');if(!res)return;try{const u=new URL(res.auth_url);if(u.protocol!=='https:'||u.hostname!=='accounts.google.com')throw new Error('Google oturum adresi geçersiz.');$('youtubeAuthLink').href=u.href;$('youtubeAuthLink').classList.remove('hidden');put('youtubeMessage','Google oturumunu açılan tarayıcıda tamamla. Bağlantı durumu burada yenilenir.');}catch(e){put('youtubeMessage',e.message);}};
  $('btnYouTubeSync').onclick=()=>{try{action('youtube-sync',period(),'youtubeMessage');}catch(e){put('youtubeMessage',e.message);}};
  $('btnAnalyticsImport').onclick=async()=>{try{const f=$('analyticsCSV').files[0];if(!f)throw new Error('CSV dosyasını seç.');if(f.size>900000)throw new Error('CSV dosyası en fazla 900 KB olabilir.');const body={...period(),text:await f.text()};const res=await action('analytics-import',body,'youtubeMessage');if(res){metricKey='';await poll();}}catch(e){put('youtubeMessage',e.message);}};
  $('btnBackup').onclick=async()=>{const res=await action('backup',{},'backupMessage');if(!res)return;const url=localURL(res.url);if(!url){put('backupMessage','Yedek indirme adresi geçersiz.');return;}$('backupDownload').href=url;$('backupDownload').download=res.filename||'komur-yedek.zip';$('backupDownload').classList.remove('hidden');put('backupMessage','Yedek hazır. ZIP dosyasını indir.');};
  $('btnRestoreBackup').onclick=async()=>{const f=$('backupFile').files[0];if(!f){put('backupMessage','Geri yüklenecek ZIP dosyasını seç.');return;}if(f.size>200*1024*1024){put('backupMessage','Yedek en fazla 200 MB olabilir.');return;}if(edited){notify('Geri yüklemeden önce taslağı kaydet veya yerel JSON kopyasını indir.');return;}if(!confirm('Yedek doğrulanacak ve bu projeye geri yüklenecek. Mevcut durumun güvenlik kopyası alınır. Devam edilsin mi?'))return;uploading=true;statusEpoch++;updateButtons();put('backupMessage','Yedek yükleniyor ve doğrulanıyor…');try{const r=await fetch('/api/backup-import?name='+encodeURIComponent(f.name),{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:f});const data=await r.json();if(!r.ok||!data.ok)throw new Error(data.message||'Yedek doğrulanamadı.');stagedBackup=data.id;}catch(e){put('backupMessage',e.message);notify(e.message);return;}finally{uploading=false;updateButtons();}const res=await action('restore-backup',{id:stagedBackup},'backupMessage');if(res){draftKey='';reviewKey='';releaseKeys={};profileDirty=false;voiceProfileDirty=false;reviewDirty=false;$('backupFile').value='';await poll();notify('Taşınabilir yedek geri yüklendi.',false);}};
  window.renderRelease=()=>{if(!st)return;renderProfile();renderEpisodes();renderVoiceCache();renderMedia();renderJob();renderPreflight();renderOutputs();renderYouTube();if(draft&&document.activeElement!==$('platformProfile')&&document.activeElement!==$('cleanExport')){$('platformProfile').value=draft.delivery?.platform||'universal';$('cleanExport').checked=draft.delivery?.clean!==false;}if(frames.length&&JSON.stringify(draft)!==frameDraft)markStoryboardStale();updateReleaseButtons();};
  renderRelease();
})();
