
const $ = (id) => document.getElementById(id);
const BUSY = ["writing", "checking", "auditing", "rendering"];
const HOOK_MECHANISMS = [
  ['zihin-okuma', 'Zihin okuma'],
  ['ortak-dusman', 'Ortak düşman'],
  ['odunc-kanit', 'Ödünç kanıt'],
  ['isimli-vaat', 'İsimli vaat'],
  ['ters-hukum', 'Ters hüküm'],
  ['merak-boslugu', 'Merak boşluğu'],
  ['etiketleme', 'Etiketleme'],
  ['hikaye-girisi', 'Hikâye girişi'],
  ['cerceve', 'Çerçeve'],
  ['bedel', 'Bedel'],
];
const HOOK_MECHANISM_NAMES = Object.fromEntries(HOOK_MECHANISMS);
let st = null;          // son durum
let draft = null;       // ekranda düzenlenen taslak
let draftKey = "";      // ekrandaki taslağın sunucudaki hâli (JSON)
let edited = false;     // kullanıcı kaydetmeden değiştirdi mi
let reviewKey = "";     // ekrana en son çizilen inceleme içeriği
let fieldId = 0;
let lexiconError = "";
let uploading = false;
let metricKey = "";
let currentArea = 'story', selectedScene = 0, baseRevision = null, pending = 0, visualBusy = false, statusEpoch = 0;
let takeKey = '', historyKey = '', polling = false, recoveryChecked = false, storedDraft = null;
let visualPlaying = false, visualTick = 0, visualLastTick = 0;
const openSceneAdvanced = new Set();
const LOCAL_KEY = 'komur-studio-draft-v1:' + location.host;
try { storedDraft = JSON.parse(localStorage.getItem(LOCAL_KEY) || 'null'); } catch (_) {}
function notify(message, error = true) {
  $('notice').textContent = message || 'İşlem tamamlanamadı.';
  $('notice').className = 'notice' + (error ? ' err' : '');
}
function remember() {
  if (!draft || !edited) return;
  try { localStorage.setItem(LOCAL_KEY, JSON.stringify({draft, baseRevision, idea:$('idea').value, saved:Date.now()})); }
  catch (_) { $('saveState').textContent = 'Tarayıcı yedeği yazılamadı'; }
}
function forget() { try { localStorage.removeItem(LOCAL_KEY); } catch (_) {} }
function syncHook() {
  const hook = draft?.hooks?.[draft.hook_index];
  const first = draft?.scenes?.[0];
  if (hook && first) { hook.text = first.text; hook.head = [...(first.head || ['', ''])]; }
}
function speechState(data) {return JSON.stringify([data?.scenes?.map(s=>[s.text,s.say,s.tone]),data?.pronunciations,data?.voice]);}
function speechChanged() {
  return Boolean(draft && st?.draft && speechState(draft) !== speechState(st.draft));
}
function dirty() {
  if (speechChanged()) delete draft.voice_take;
  edited = true;
  updateButtons();
  if (st && draft) { showPreview(); renderReadiness(); }
}
function setArea(area) {
  if(!['idea','story','look','voice','publish'].includes(area))area='idea';
  currentArea = area;
  document.body.dataset.area=area;
  document.querySelectorAll('[data-area]').forEach(b => b.setAttribute('aria-current', b.dataset.area === (area==='voice'?'look':area) ? 'step' : 'false'));
  document.querySelectorAll('.work-area').forEach(el => el.classList.toggle('hidden', el.id !== 'area-' + area));
  $('noDraft').classList.toggle('hidden', !!draft || area === 'idea' || area === 'voice');
  $('review').classList.toggle('hidden', !draft && area !== 'voice');
  $('draftVoiceControls').classList.toggle('hidden', !draft);
  if (area === 'voice') {
    refreshLocalVoiceForm();
    loadLocalVoices();
  }
  $('btnRender').classList.toggle('hidden',area!=='publish');
  window.updateWorkflowButtons?.();
}


async function api(path, body) {
  if (body !== undefined) { pending++; statusEpoch++; updateButtons(); }
  try {
    const r = await fetch(path, body === undefined ? {cache:'no-store'} : {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
    let data;
    try { data = await r.json(); } catch (_) { throw new Error('Sunucudan geçerli bir yanıt alınamadı.'); }
    if (!r.ok && !data.message) data.message = 'İstek başarısız (' + r.status + ').';
    data._http = r.status;
    return data;
  } finally { if (body !== undefined) { pending--; updateButtons(); } }
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
}

function field(label, value, onInput, rows) {
  const wrap = document.createElement("div");
  wrap.innerHTML = `<label>${esc(label)}</label>`;
  const el = document.createElement(rows ? "textarea" : "input");
  el.id = "field-" + (++fieldId);
  wrap.querySelector("label").htmlFor = el.id;
  if (rows) el.rows = rows;
  el.value = value ?? "";
  el.addEventListener("input", () => { onInput(el.value); dirty(); });
  wrap.appendChild(el);
  return wrap;
}

function selectField(label, options, value, change) {
  const wrap = document.createElement('div');
  const id = 'select-' + (++fieldId);
  wrap.innerHTML = `<label for="${id}">${esc(label)}</label><select id="${id}">${options.map(([v,n]) => `<option value="${esc(v)}">${esc(n)}</option>`).join('')}</select>`;
  const el = wrap.querySelector('select'); el.value = value || '';
  el.onchange = () => {change(el.value); dirty();};
  return wrap;
}

function renderStory() {
  const box=$('storyFields'); box.innerHTML='';
  const series=(st.story_options||{}).series||{};
  box.appendChild(selectField('Kömür serisi', [['','Seri seçilmedi'],...Object.entries(series).map(([id,s])=>[id,s.name])], (draft.story||{}).series, value=>{
    if (!value) delete draft.story;
    else { draft.story={series:value,takeaway:(draft.story||{}).takeaway||'',promise:(draft.story||{}).promise||'',payoff_scene:(draft.story||{}).payoff_scene||draft.scenes.at(-1)?.id};
      draft.scenes.forEach((s,i)=>s.beat=s.beat||(i===0?'hook':i===draft.scenes.length-1?'callback':'proof')); }
    renderStory(); renderScenes();
  }));
  if(draft.story) {
    box.appendChild(field('İzleyicide kalacak tek fikir',draft.story.takeaway,v=>draft.story.takeaway=v));
    box.appendChild(field('Açılışta verilen vaat / soru',draft.story.promise,v=>draft.story.promise=v));
    box.appendChild(selectField('Vaadin karşılandığı sahne',draft.scenes.map(s=>[s.id,s.id]),draft.story.payoff_scene,v=>draft.story.payoff_scene=v));
  }
  const hooks = draft.hooks || [];
  const gate = $('hookGate'), grid = $('hookGrid');
  if (gate) gate.classList.toggle('hidden', !hooks.length);
  if (!grid) return;
  grid.innerHTML = '';
  grid.classList.toggle('hidden', !hooks.length);
  hooks.forEach((hook, index) => {
    const isSelected = draft.hook_index === index;
    const card = document.createElement('article');
    card.className = 'hook-card' + (isSelected ? ' selected' : '');
    if (isSelected) card.setAttribute('aria-current', 'true');

    const top = document.createElement('div');
    top.className = 'hook-card-top';
    const name = document.createElement('strong');
    name.textContent = hook.label || `Açılış ${index + 1}`;
    top.appendChild(name);
    if (isSelected) {
      const selBadge = document.createElement('span');
      selBadge.className = 'hook-badge is-selected';
      selBadge.textContent = 'SEÇİLİ';
      top.appendChild(selBadge);
    }
    card.appendChild(top);

    const badges = document.createElement('div');
    badges.className = 'hook-badges';
    const mechBadge = document.createElement('span');
    const syncMechBadge = () => {
      const label = HOOK_MECHANISM_NAMES[hook.mechanism];
      mechBadge.className = 'hook-badge mech' + (label ? '' : ' empty');
      mechBadge.textContent = label || 'Belirtilmedi';
    };
    syncMechBadge();
    badges.appendChild(mechBadge);
    card.appendChild(badges);

    const headLines = Array.isArray(hook.head) ? hook.head.slice(0, 2) : [];
    if (headLines.some(line => String(line || '').trim())) {
      const preview = document.createElement('div');
      preview.className = 'hook-head-preview';
      preview.setAttribute('aria-label', 'Başlık önizlemesi');
      headLines.forEach(line => {
        const span = document.createElement('span');
        span.textContent = line || '';
        preview.appendChild(span);
      });
      card.appendChild(preview);
    }

    card.appendChild(selectField(
      'Kanca mekanizması',
      [['', 'Belirtilmedi'], ...HOOK_MECHANISMS],
      hook.mechanism || '',
      v => {
        if (v) hook.mechanism = v;
        else delete hook.mechanism;
        syncMechBadge();
      }
    ));
    card.appendChild(field('Açılış metni', hook.text, v => hook.text = v, 2));

    const actions = document.createElement('div');
    actions.className = 'hook-card-actions';
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'ghost hook-choice';
    button.textContent = isSelected ? 'Seçili açılışı uygula' : 'Bu açılışı kullan';
    button.onclick = async () => {
      if (edited && !(await save())) return;
      const res = await api('/api/hook', {index});
      if (!res.ok) { notify(res.message || (res.errors || []).join('\n')); return; }
      edited = false; draftKey = ''; reviewKey = ''; await poll();
    };
    actions.appendChild(button);
    card.appendChild(actions);
    grid.appendChild(card);
  });
}

function supportFields(s) {
  const details=document.createElement('details');details.style.marginTop='10px';
  const summary=document.createElement('summary');summary.textContent='Anlatımı destekleyen görsel';details.appendChild(summary);
  const body=document.createElement('div');details.appendChild(body);
  function draw() {
    body.innerHTML='';
    if(s.visual_plan){
      body.appendChild(selectField('Otomatik görsel',[['realistic','Gerçekçi görsel · gerekirse canlandırma'],['animation','Konuya özel canlandırma'],['manual','Mevcut görseli elle düzenle']],s.visual_plan.mode,v=>{if(v==='manual'){delete s.visual_plan;if(s.support)delete s.support.generation_key;draw();}else s.visual_plan.mode=v;}));
      body.appendChild(field('Bu sahnede ne gösterilsin?',s.visual_plan.prompt,v=>{s.visual_plan.prompt=v;},3));
    }
    body.appendChild(selectField('Görsel türü',[['','Yok'],['diagram','Şema / grafik (isteğe bağlı)'],['image','Fotoğraf / görsel'],['video','Video / ekran kaydı'],['catalog','İkon (dekor)'],...(s.support?.kind==='animation'?[['animation','Konuya özel canlandırma']]:[])],(s.support||{}).kind,value=>{
      if(value==='animation')return;
      delete s.visual_plan;
      if(!value)delete s.support;
      else s.support={kind:value,alt:(s.head||[]).join(' '),...(value==='diagram'?{model:'boundary',labels:['Görünen','Ötesi']}:{})};
      draw();
    }));
    const a=s.support;if(!a)return;
    if(['image','video'].includes(a.kind))body.appendChild(selectField('Görsel yerleşimi',[['card','Kart'],['scene','Geniş sahne']],a.presentation||'card',v=>{a.presentation=v;if(v!=='scene'){delete a.focus;if(s.visual_plan)delete s.visual_plan.focus;}draw();}));
    if(['image','video','animation'].includes(a.kind)&&a.presentation==='scene') {
      body.appendChild(selectField('Anlatılan ayrıntıya yaklaş',[['','Kadrajı koru'],['detail','Cevap kelimesinde ayrıntıyı aç']],a.focus?'detail':'',v=>{
        if(v){a.focus={x:50,y:50,scale:1.15};if(s.visual_plan)s.visual_plan.focus={...a.focus};}
        else {delete a.focus;if(s.visual_plan)delete s.visual_plan.focus;}
        draw();
      }));
      if(a.focus)for(const [key,label,min,max,step] of [['x','Ayrıntının yatay konumu (%)',0,100,1],['y','Ayrıntının dikey konumu (%)',0,100,1],['scale','Yakınlaşma miktarı',1,1.35,.01]]) {
        const control=field(label,a.focus[key],v=>{a.focus[key]=v.trim()?Number(v):null;if(s.visual_plan)s.visual_plan.focus={...a.focus};});
        const input=control.querySelector('input');input.type='number';input.min=String(min);input.max=String(max);input.step=String(step);body.appendChild(control);
      }
    }
    body.appendChild(field('Görselin anlattığı şey',a.alt,v=>a.alt=v));
    body.appendChild(field('Kısa görsel başlığı',a.title,v=>{if(v.trim())a.title=v;else delete a.title;}));
    if(a.kind==='diagram') {
      const names={journey:'Yolculuk',boundary:'Sınır ve ötesi',expansion:'Genişleme',flow:'İşlem / neden-sonuç',comparison:'Karşılaştırma',cycle:'Döngü',circuit:'Elektrik devresi',orbit:'Yörünge',balance:'Denge',network:'Ağ'};
      body.appendChild(selectField('Model',(st.story_options?.models||Object.keys(names)).map(v=>[v,names[v]||v]),a.model,v=>{a.model=v;}));
      body.appendChild(field('Model etiketleri (2–4 satır)',(a.labels||[]).join('\n'),v=>a.labels=v.split('\n').map(x=>x.trim()).filter(Boolean),3));
    } else if(a.kind==='animation') {
      const note=document.createElement('p');note.className='sub';note.textContent='Bu sahnenin nesneleri ve hareketleri hikâyeye özel hazırlandı.';body.appendChild(note);
    } else if(a.kind==='catalog') {
      body.appendChild(field('İngilizce nesne araması',a.query,v=>a.query=v));
    } else {
      const label=document.createElement('label');label.textContent='Görsel veya kısa video seç (en fazla 50 MB)';
      const input=document.createElement('input');input.type='file';input.id='upload-'+(++fieldId);label.htmlFor=input.id;
      input.accept=a.kind==='image'?'.png,.jpg,.jpeg,.webp':'.mp4,.webm,.mov';
      const message=document.createElement('div');message.className='sub';message.textContent=a.src?'Dosya seçili: '+a.src.split('/').at(-1):'Henüz dosya seçilmedi.';
      input.onchange=async()=>{const file=input.files[0];if(!file)return;if(file.size>50*1024*1024){notify('En fazla 50 MB seç.');return;}
        uploading=true;input.disabled=true;updateButtons();message.textContent='Dosya hazırlanıyor…';
        try{const response=await fetch('/api/assets?'+new URLSearchParams({name:file.name,source:a.source||'',license:a.license||'',credit:a.credit||''}),{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});const result=await response.json();
          if(!result.ok)throw new Error(result.message);if(s.support===a){a.src=result.src;delete a.generation_key;delete s.visual_plan;dirty();message.textContent=file.name+' hazır.';}}
        catch(e){message.textContent=e.message;}finally{uploading=false;input.disabled=false;updateButtons();}};
      body.append(label,input,message);
      const stored=(st.studio?.media||[]).filter(m=>m.kind===a.kind);
      if(stored.length)body.append(selectField('Kütüphaneden kullan',[['','Bir dosya seç'],...stored.map(m=>[m.path,m.name+' · '+(m.license||'lisans bilinmiyor')])],a.src||'',v=>{const chosen=stored.find(m=>m.path===v);if(chosen){a.src=chosen.path;a.source=chosen.source;a.license=chosen.license;a.credit=chosen.credit;delete a.generation_key;delete s.visual_plan;draw();}}));
      body.appendChild(field('Kaynak',a.source,v=>a.source=v));
      body.appendChild(field('Lisans / kullanım izni',a.license,v=>a.license=v));
      body.appendChild(field('Kaynak / kullanım kredisi',a.credit,v=>a.credit=v));
    }
    for(const [key,label] of [['at_word','Görselin geldiği kelime numarası'],['reveal_word','Cevabın açıldığı kelime numarası']]) {
      body.appendChild(field(label+' (isteğe bağlı)',a[key],v=>{
        if(v.trim())a[key]=Number(v);else delete a[key];
        if(s.visual_plan)for(const cue of ['at_word','reveal_word']){if(cue in a)s.visual_plan[cue]=a[cue];else delete s.visual_plan[cue];}
      }));
    }
  }
  draw();return details;
}

// Sahne tonu editör notudur. Yerel motor metindeki oyunculuk etiketlerini okumaz.
function toneSelect(s) {
  const wrap = document.createElement("div");
  wrap.innerHTML = `<label>Ses tonu (editör notu)</label>`;
  const sel = document.createElement("select");
  const known = (st.tones || []).map(t => t.id);
  const opts = [`<option value="">Doğal anlatım (özel ton yönlendirmesi yok)</option>`];
  if (s.tone && !known.includes(s.tone)) opts.push(`<option value="${esc(s.tone)}" selected>${esc(s.tone)} (geçersiz)</option>`);
  (st.tones || []).forEach(t => opts.push(
    `<option value="${esc(t.id)}"${t.id === s.tone ? " selected" : ""}>${esc(t.id)}: ${esc(t.desc)}</option>`));
  sel.innerHTML = opts.join("");
  sel.id = "tone-" + (++fieldId); wrap.querySelector("label").htmlFor = sel.id;
  sel.onchange = () => {
    if (sel.value) s.tone = sel.value; else delete s.tone;
    dirty();
  };
  wrap.appendChild(sel);
  return wrap;
}

// Sahnenin arka plan ikonu: İngilizce katalog sorgusu (boşsa o sahnede görsel olmaz)
function bgField(s) {
  return field("Arka plan görseli (İngilizce)", s.bg, v => {
    const t = v.trim();
    if (t) s.bg = t; else delete s.bg;
  });
}

function renderScenes() {
  const box = $("scenes");
  box.innerHTML = "";
  renderSceneNav();
  (draft.scenes || []).forEach((s, i) => {
    if (i !== selectedScene) return;
    const card = document.createElement("div");
    card.className = "scene";
    const beatNames={hook:'Açılış',question:'Soru',tension:'Merak',proof:'Kanıt',reveal:'Açıklama',payoff:'Sonuç',callback:'Kapanış'};
    card.innerHTML = `<h3><span>Sahne ${i + 1}${beatNames[s.beat]?' · '+beatNames[s.beat]:''}</span></h3>`;
    const del = document.createElement("button");
    del.className = "del"; del.textContent = "Sil";
    del.disabled = draft.scenes.length < 2;
    del.onclick = () => {
      if (!confirm(`"${s.id}" sahnesi silinsin mi?`)) return;
      if(draft.story?.payoff_scene===s.id) draft.story.payoff_scene=draft.scenes.filter(x=>x!==s).at(-1)?.id;
      draft.scenes.splice(i, 1); selectedScene=Math.min(i,draft.scenes.length-1); syncHook(); dirty(); renderScenes(); renderRanges(); renderStory();
    };
    card.querySelector("h3").appendChild(del);
    const tools=document.createElement('div');tools.className='scene-tools';
    for(const [label,action,disabled] of [
      ['↑ Yukarı',()=>moveScene(i,-1),i===0], ['↓ Aşağı',()=>moveScene(i,1),i===draft.scenes.length-1],
      ['Çoğalt',()=>{const copy=structuredClone(s);copy.id=uniqueSceneId(s.id+'-kopya');draft.scenes.splice(i+1,0,copy);selectedScene=i+1;sceneStructureChanged();},false]]) {
      const button=document.createElement('button');button.className='ghost';button.textContent=label;button.disabled=disabled;button.onclick=action;tools.append(button);
    }
    const advanced=document.createElement('details');advanced.className='section scene-advanced';
    if(openSceneAdvanced.has(s.id))advanced.open=true;
    advanced.addEventListener('toggle',()=>{if(advanced.open)openSceneAdvanced.add(s.id);else openSceneAdvanced.delete(s.id);});
    advanced.appendChild(Object.assign(document.createElement('summary'),{textContent:'Gelişmiş sahne ayarları'}));
    advanced.append(tools);
    advanced.appendChild(selectField('Sahne düzeni', [['none','Yalın anlatım'],['ask','Soru balonu'],['made','Dosya / sonuç'],['list','Liste'],['vs','Karşılaştırma']],s.visual||'none',v=>{s.visual=v;renderScenes();}));

    const head = Array.isArray(s.head) ? s.head : ["", ""];
    const two = document.createElement("div");
    two.className = "two";
    two.appendChild(field("Başlık 1. satır", head[0], v => { s.head = [v, (s.head || [])[1] || ""]; if(i===0)syncHook(); renderSceneNav(); }));
    two.appendChild(field("Başlık 2. satır", head[1], v => { s.head = [(s.head || [])[0] || "", v]; if(i===0)syncHook(); renderSceneNav(); }));
    card.appendChild(two);

    if (s.visual === "ask" || s.visual === "made") card.appendChild(field("Balon", s.ask, v => { s.ask = v; }));
    if (s.visual === "ask") card.appendChild(field("Not", s.note, v => { s.note = v; }));
    if (s.visual === "made") card.appendChild(field("Dosya", s.file, v => { s.file = v; }));
    if (s.visual === "list") {
      card.appendChild(field("Liste başlığı", s.title, v => { s.title = v; }));
      card.appendChild(field("Maddeler (her satır bir madde)", (s.items || []).join("\n"),
        v => { s.items = v.split("\n").map(x => x.trim()).filter(Boolean); }, 3));
    }
    if(s.visual==='vs') {
      for(const [key,label] of [['a','Sol taraf'],['b','Sağ taraf']]) {
        s[key]=s[key]||{label:'',text:''};
        card.appendChild(field(label+' başlığı',s[key].label,v=>s[key].label=v));
        card.appendChild(field(label+' açıklaması',s[key].text,v=>s[key].text=v,2));
      }
    }
    card.appendChild(field("Kömür ne söylesin?", s.text, v => { s.text = v; s.say = v; if(i===0)syncHook(); updateTokenHelp(); renderSceneNav(); window.refreshWordTiming?.(s); window.renderAssistantProposal?.(); }, 4));
    window.appendSceneAssistant?.(card,s,i);
    card.appendChild(toneSelect(s));
    const stageNames={anlat:'Doğal anlat',goster:'Görsele bak ve göster',sor:'İzleyiciye sor',tepki:'Kısa tepki ver',yaklas:'Önemli ayrıntıya yaklaş',gec:'Sonraki adıma yer aç'};
    advanced.appendChild(selectField('Kömür hareketi',[['','Önceki yerleşim'],...Object.entries(stageNames)],s.blocking,v=>{if(v)s.blocking=v;else delete s.blocking;}));
    if(draft.story)advanced.appendChild(selectField('Hikâyedeki görevi',(st.story_options?.beats||[]).map(v=>[v,({hook:'Açılış',question:'Tahmin / soru',tension:'Merak / gerilim',proof:'Kanıt / model',reveal:'Açıklama',payoff:'Sonuç',callback:'Açılışa dönüş'})[v]]),s.beat,v=>s.beat=v));
    const fine = document.createElement('details');
    const fineSummary = document.createElement('summary');fineSummary.textContent='İnce ayar · vurgu ve duraklama';fine.append(fineSummary);
    const tokenHelp = document.createElement("div");
    tokenHelp.className = "token-help sub";
    function updateTokenHelp() {
      const tokens = String(s.text || "").replace(/\[[^\]]*\]/g, " ").replace(/[“”"]/g, "").trim().split(/\s+/).filter(Boolean);
      tokenHelp.textContent = tokens.map((w, i) => `${i + 1}: ${w}`).join(" · ");
    }
    updateTokenHelp();
    fine.appendChild(tokenHelp);
    for (const [key, label] of [["emphasis", "Vurgulanacak kelime numaraları"], ["pause_after", "Ardındaki duraklama korunacak kelime numaraları"]]) {
      fine.appendChild(field(label + " (virgülle, isteğe bağlı)", (s[key] || []).join(", "), v => {
        s[key] = v.trim() ? v.split(",").map(x => Number(x.trim())) : [];
      }));
    }
    fine.appendChild(bgField(s));
    window.appendWordTiming?.(advanced,s);
    advanced.appendChild(supportFields(s));
    advanced.appendChild(stageFields(s));
    advanced.appendChild(fine);
    card.appendChild(advanced);
    box.appendChild(card);
  });
  window.renderAssistantProposal?.();
  window.updateWorkflowButtons?.();
}

// Paylaşım metni: tek başlık + açıklama, etiketler platforma göre (boşlukla ayrılmış)
function renderPost() {
  const box = $("post");
  box.innerHTML = "";
  const post = () => (draft.post = draft.post || {title: "", description: "", tags: {}});
  const p = draft.post || {};
  box.appendChild(field("Paylaşım başlığı (tüm platformlar)", p.title, v => { post().title = v; }));
  box.appendChild(field("Açıklama", p.description, v => { post().description = v; }, 3));
  for (const [key, name] of [["youtube", "YouTube Shorts"], ["tiktok", "TikTok"], ["instagram", "Instagram Reels"]]) {
    const tags = (p.tags || {})[key] || [];
    box.appendChild(field(`${name} etiketleri`, tags.join(" "), v => {
      const t = post(); t.tags = t.tags || {};
      t.tags[key] = v.split(/\s+/).filter(Boolean);
    }));
  }
}

// Müzik: İngilizce arama sorgusu; değişince önceki parça kimliği silinir (render yeni parça seçer)
function renderMusic() {
  const box = $("musicField");
  box.innerHTML = "";
  const m = draft.music || {};
  const f = field("Müzik (İngilizce arama sorgusu)", m.mood, v => {
    const t = v.trim();
    draft.music = t ? {mood: t} : undefined;
  });
  if (m.name) f.appendChild(Object.assign(document.createElement("div"), {className: "sub", textContent: "Önceki parça: " + m.name}));
  box.appendChild(f);
  const sounds=(st.studio?.media||[]).filter(m=>m.kind==='audio');
  const ambient=selectField('Yerel ambiyans (isteğe bağlı)',[['','Ambiyans kullanma'],...sounds.map(m=>[m.path,m.name+' · '+(m.license||'lisans bilinmiyor')])],draft.sound_design?.ambience?.src||'',v=>{if(v)draft.sound_design={enabled:true,ambience:{src:v,volume_db:-32}};else delete draft.sound_design;renderMusic();});box.appendChild(ambient);
  if(draft.sound_design?.ambience){const volume=field('Ambiyans seviyesi (dB)',draft.sound_design.ambience.volume_db??-32,v=>draft.sound_design.ambience.volume_db=Number(v));const input=volume.querySelector('input');input.type='number';input.min='-60';input.max='-12';input.step='1';box.append(volume);}
}

function renderVoice() {
  const box = $("voiceFields"); box.innerHTML = "";
  if (localVoiceOptions) $("draftVoiceName").value = draft.voice || localVoiceOptions.default_voice;
  const pause = field("Normal duraklama sınırı (saniye)", draft.max_pause ?? .65, value => {
    draft.max_pause = value.trim() ? Number(value) : null;
  });
  const pauseInput = pause.querySelector("input");
  Object.assign(pauseInput, {type: "number", step: ".05", min: ".15", max: "3"});
  box.append(pause);
  lexiconError = "";
  box.appendChild(field("Telaffuz (her satır: yazım = okunuş)", Object.entries(draft.pronunciations || {}).map(([a,b]) => `${a} = ${b}`).join("\n"), v => {
    const entries = {}; lexiconError = "";
    for (const line of v.split("\n").filter(x => x.trim())) {
      const i = line.indexOf("=");
      if (i < 1 || !line.slice(i + 1).trim()) { lexiconError = "Telaffuzu yazım = okunuş biçiminde yaz."; continue; }
      const key = line.slice(0, i).trim();
      if (Object.hasOwn(entries, key)) lexiconError = "Aynı yazım için tek okunuş kullan.";
      Object.defineProperty(entries, key, {value:line.slice(i + 1).trim(), enumerable:true, configurable:true});
    }
    draft.pronunciations = entries;
  }, 3));
  renderTakes();
  renderRanges();
}

function renderRanges() {
  for (const id of ["previewStart", "previewEnd"]) {
    const old = $(id).value;
    $(id).innerHTML = (draft.scenes || []).map((s,i) => `<option value="${i}">${i+1}. ${esc(s.id)}</option>`).join("");
    $(id).value = old && Number(old) < draft.scenes.length ? old : id === "previewEnd" ? String(draft.scenes.length-1) : "0";
  }
}

function renderTakes() {
  if (!draft) return;
  const takes = speechChanged() ? [] : (st.preview || {}).takes || [];
  const select = $("voiceTake");
  const markup = `<option value="">Son uygun okuma / henüz yoksa üret</option>` + takes.map(t => `<option value="${esc(t.id)}">${esc(t.label)}</option>`).join("");
  if (select.innerHTML !== markup) select.innerHTML = markup;
  select.value = draft.voice_take || "";
  select.onchange = () => { if (select.value) draft.voice_take = select.value; else delete draft.voice_take; dirty(); };
}

function renderWorldPreview() {
  const id=$('world').value;
  const world=(st.worlds||[]).find(w=>w.id===id);
  const figure=$('worldPreview'), img=$('worldPreviewImage'), hint=$('worldPreviewHint');
  figure.classList.toggle('hidden',!id);
  if(!id){img.removeAttribute('src');return;}
  $('worldPreviewName').textContent=world?.name||id;
  hint.textContent='Önizleme yükleniyor…';
  img.classList.add('hidden');
  img.alt=(world?.name||id)+' görsel dünya önizlemesi';
  img.onload=()=>{img.classList.remove('hidden');hint.textContent='Renk, dekor ve yazı stilinin örnek görünümü.';};
  img.onerror=()=>{img.classList.add('hidden');hint.textContent='Bu dünya için önizleme bulunamadı.';};
  img.src='/world-preview/'+encodeURIComponent(id)+'.webp';
}

function renderReview() {
  $("title").textContent = draft.title || "(başlıksız)";
  $("slug").textContent = draft.slug || "";

  // İzinli dünyalar + taslağın şu anki dünyası (son videolarda kullanıldıysa işaretli)
  const ws = [...(st.worlds || [])];
  if (draft.world && !ws.some(w => w.id === draft.world)) ws.unshift({id: draft.world, name: draft.world, allowed: false});
  $("world").innerHTML = (draft.world ? "" : `<option value="">(seçilmedi)</option>`) + ws.map(w =>
    `<option value="${esc(w.id)}"${w.id === draft.world ? " selected" : ""}>${esc(w.name)}</option>`).join("");
  $("world").onchange = () => { draft.world = $("world").value || undefined; edited = true; renderWorldPreview(); updateButtons(); };
  renderWorldPreview();

  renderMusic();
  renderStory();
  renderRecommendedWorlds();

  // Anlatım tarzı yalnız okunur; değiştirmek için "Tekrar yaz"
  const sty = (st.styles || []).find(x => x.id === draft.style);
  $("styleName").textContent = "Anlatım tarzı: " + (sty ? sty.name : (draft.style || "Klasik"));

  renderPost();

  const ch = st.changes || [];
  $("changesBox").classList.toggle("hidden", !ch.length);
  $("changes").innerHTML = ch.map(c => {
    const show = v => typeof v === "string" ? v : JSON.stringify(v);
    return `<div class="change"><div><b>${esc(c.scene)}</b> · ${esc(c.field)}</div>
      <div><del>${esc(show(c.old))}</del></div><div><ins>${esc(show(c.new))}</ins></div>
      ${c.why ? `<div class="why">${esc(c.why)}</div>` : ""}</div>`;
  }).join("");

  const checks = [...(st.errors || []).map(e => `<li class="error">${esc(e)}</li>`),
                  ...(st.warnings || []).map(w => `<li class="warn">${esc(w)}</li>`)];
  $("checkBox").classList.toggle("hidden", !checks.length);
  $("checks").innerHTML = checks.join("");

  const rv = st.reverted || [];
  $("revertedBox").classList.toggle("hidden", !rv.length);
  $("reverted").innerHTML = rv.map(p => `<li>${esc(p)}</li>`).join("");

  renderScenes();
  renderVoice();
  window.renderWorkspace?.();
  setArea(currentArea);
}

function updateButtons() {
  const busy = pending > 0 || visualBusy || uploading || st && (BUSY.includes(st.state) || (st.preview || {}).state === "running" || st.ideas?.state==='running' || st.assistant?.state==='running' || st.studio?.job?.state==='running');
  const hasErrors = st && (st.errors || []).length > 0;
  $("btnWrite").disabled = busy;
  $("btnSave").disabled = busy || !draft;
  $("btnRewrite").disabled = busy || !draft;
  $("btnRender").disabled = busy || !draft || (hasErrors && !edited);
  $("btnRender").title = hasErrors && !edited ? "Önce kural hatalarını düzeltip kaydet." : "";
  const pv = (st && st.preview) || {};
  $("btnPreview").disabled = busy || !draft || !["ready","done"].includes(st.state) || pv.state === "running";
  $("btnNewTake").disabled = $("btnPreview").disabled;
  $("voiceTake").disabled = busy || speechChanged();
  $("draftVoiceName").disabled = busy || !draft || !localVoiceOptions;
  $('btnMetric').disabled=busy;
  document.querySelectorAll('.hook-choice').forEach(b=>b.disabled=busy);
  $('btnVisualPreview').disabled=busy||!draft;
  $('btnAddScene').disabled=busy||!draft;

  $('saveState').textContent = pending ? 'İşlem sürüyor…' : edited ? 'Kaydedilmemiş düzenlemeler' : draft ? 'Tüm değişiklikler kaydedildi' : 'Yeni video';
  window.updateReleaseButtons?.();
  window.updateWorkflowButtons?.();
  if(edited) {
    window.markStoryboardStale?.();
    remember();
    if($('visualFrame').getAttribute('src')) $('visualHint').textContent='Önizleme son oluşturulan sürümdür. Düzenlemelerini görmek için yeniden oluştur. Süreler tahminidir.';
  }
}

function showPreview() {
  const pv = speechChanged() ? {} : st.preview || {};
  $("previewMsg").textContent = pv.state === "running" ? "Ses hazırlanıyor…" : (pv.state === "error" ? pv.message : "");
  $("previewMsg").className = "msg" + (pv.state === "error" ? " err" : "");
  if (pv.state === "ready" && pv.version) {
    const src = "/preview.mp3?v=" + pv.version;
    if (!$("previewAudio").src.endsWith(src)) $("previewAudio").src = src;
    $("previewAudio").classList.remove("hidden");
  } else if (pv.state !== "running") {
    $("previewAudio").pause(); $("previewAudio").classList.add("hidden");
  }
  $("voiceWarnings").innerHTML = (pv.warnings || []).map(w => `<li>${esc(w)}</li>`).join("");
  renderTakes();
}

function fmt(sec) {
  const m = Math.floor(sec / 60), s = Math.floor(sec % 60);
  return m ? `${m} dk ${s} sn` : `${s} sn`;
}

function showStatus() {
  const busy = BUSY.includes(st.state) || st.ideas?.state==='running' || st.assistant?.state==='running';
  $("dot").className = "dot " + (busy ? "busy" : st.state === "error" ? "err" : st.state === "idle" ? "" : "ok");
  $("step").textContent = st.ideas?.state==='running'?'Fikirler hazırlanıyor':st.assistant?.state==='running'?'Sahne önerisi hazırlanıyor':st.step || ({idle:'Hazır',ready:'Hikâye hazır',done:'Video hazır',error:'İşlem tamamlanamadı'})[st.state] || st.state;
  $("elapsed").textContent = busy && st.ideas?.state!=='running' && st.assistant?.state!=='running' && st.started ? "· " + fmt(Date.now() / 1000 - st.started) : "";
  $("message").textContent = st.ideas?.state==='running'?st.ideas.message:st.assistant?.state==='running'?st.assistant.message:st.message || (st.state === "writing" ? "Gemini çalışıyor; bu adım birkaç dakika sürebilir." : "");
  $("message").className = "msg" + (st.state === "error" ? " err" : "");

  const log = st.log || [];
  $("btnJobLog").disabled = !log.length;
  $("log").textContent = log.join("\n");
  $("log").scrollTop = $("log").scrollHeight;

  const banners = [];
  if (!st.out_ok) banners.push("Çıktı klasörü bulunamadı (KOMUR_OUT). Videolar yazılamayabilir.");
  if (st.dirty_scenes) banners.push("scenes.json'da kaydedilmemiş bir önceki iş var (örneğin yarıda kalan bir render).");
  $("banners").innerHTML = banners.map(b => `<div class="banner">${esc(b)}</div>`).join("");

  if (st.draft) {
    const key = JSON.stringify(st.draft);
    const canRefresh = !draft || !document.activeElement.matches("input, textarea, select");
    if (key !== draftKey && !edited && canRefresh) {
      draft = JSON.parse(key); draftKey = key; baseRevision = st.draft_revision ?? null; selectedScene=Math.min(selectedScene,Math.max(0,draft.scenes.length-1));
    }
    $("review").classList.remove("hidden");
    // Yalnızca içerik değiştiyse yeniden çiz; kullanıcı bir alandayken veya düzenlerken asla.
    const rKey = JSON.stringify([st.draft, st.changes, st.errors, st.warnings, st.reverted]);
    if (rKey !== reviewKey && !edited && canRefresh) {
      reviewKey = rKey;
      renderReview();
    }
  } else if(!draft) {
    $("review").classList.add("hidden");
  }
  setArea(currentArea);
  if (!recoveryChecked) {
    recoveryChecked=true;
    if(storedDraft?.draft && JSON.stringify(storedDraft.draft)!==JSON.stringify(st.draft)) $('recovery').classList.remove('hidden');
    else if(storedDraft) forget();
  }
  renderReadiness(); renderHistory();

  if (st.state === "done" && st.video) {
    const name = st.video.split(/[\\/]/).pop();
    const v = "?v=" + Math.round(st.started || 0);  // yeniden render edilince yeni dosya gelsin
    const src = "/video/" + encodeURIComponent(name) + v;
    if (!$("video").src.endsWith(src)) {
      $("video").src = src;
      $("video").poster = "/cover/" + encodeURIComponent(name.replace(/\.mp4$/, "-kapak.png")) + v;
    }
    $("result").classList.remove("hidden");
    $("downloadVideo").href=src; $("downloadCover").href=$("video").poster;
  } else if (BUSY.includes(st.state)) {
    $("result").classList.add("hidden");
  }
  if ($("publishEmpty")) $("publishEmpty").classList.toggle("hidden", !$("result").classList.contains("hidden"));
  showPreview();
  renderMeasurements();
  window.renderRelease?.();
  window.renderWorkspace?.();
  updateButtons();
}

const metricLabels={slug:'Video kodu',test_id:'Karşılaştırma grubu',variant:'Açılış / alternatif adı',views:'İzlenme',viewed_3s:'En az 3 saniye izleme',completions:'Tamamlama',avg_watch_seconds:'Ortalama izlenme (sn)',duration_seconds:'Video süresi (sn)',shares:'Paylaşım',saves:'Kaydetme'};
function metricForm(record={}) {
  const box=$('metricFields');box.innerHTML='';
  const platform=document.createElement('div');platform.innerHTML='<label for="metric-platform">Platform</label><select id="metric-platform"><option value="youtube">YouTube</option><option value="instagram">Instagram</option><option value="tiktok">TikTok</option></select>';box.appendChild(platform);$('metric-platform').value=record.platform||'instagram';
  for(const [key,label] of Object.entries(metricLabels)){
    const wrap=document.createElement('div');const id='metric-'+key;wrap.innerHTML=`<label for="${id}">${esc(label)}</label><input id="${id}">`;
    const input=wrap.querySelector('input');input.value=record[key]??'';
    if(!['slug','test_id','variant'].includes(key)){input.type='number';input.min='0';input.step=key.includes('seconds')?'0.1':'1';}
    box.appendChild(wrap);
  }
}
function renderMeasurements(){
  const data=st.engagement||{};const key=JSON.stringify(data);if(key===metricKey)return;metricKey=key;
  const old=$('metricRecord').value;
  $('metricRecord').innerHTML='<option value="">Yeni ölçüm</option>'+(data.records||[]).map(r=>`<option value="${esc(r.id)}">${esc(r.platform+' · '+r.test_id+' · '+r.variant)}</option>`).join('');
  $('metricRecord').value=old;
  $('metricMessage').textContent=data.error||'';
  const pct=v=>v==null?'—':(v*100).toFixed(1)+'%';
  const sec=v=>v==null?'—':v.toFixed(1);
  const hooks=data.hooks||[];
  $('hookSummary').innerHTML=hooks.length?'<table style="width:100%;text-align:left;border-spacing:8px"><thead><tr><th>Platform</th><th>Mekanizma</th><th>Video</th><th>İzlenme</th><th>3 sn</th><th>Ort. sn</th></tr></thead><tbody>'+hooks.map(r=>`<tr><td>${esc(r.platform)}</td><td>${esc(r.label)}</td><td>${r.videos}${r.videos<3?' (az veri)':''}</td><td>${r.views}</td><td>${pct(r.viewed_3s_rate)}</td><td>${sec(r.avg_watch_seconds)}</td></tr>`).join('')+'</tbody></table><p>Her video bir kez, en çok izlenmeli ölçümüyle sayılır. Video süreleri farklı olabilir; bu bir gözlemdir, neden-sonuç kanıtı değil.</p>':'<p>Henüz yok: kanca mekanizması seçili bir video üretip ölçümünü kaydet.</p>';
  $('metricSummary').innerHTML='<table style="width:100%;text-align:left;border-spacing:8px"><thead><tr><th>Platform / grup / alternatif</th><th>İzlenme</th><th>3 sn</th><th>Tamamlama</th><th>Ort. sn</th><th>Paylaşım</th><th>Kaydetme</th></tr></thead><tbody>'+(data.summary||[]).map(r=>`<tr><td>${esc(r.platform+' / '+r.test_id+' / '+r.variant)}</td><td>${r.views}</td><td>${pct(r.viewed_3s_rate)}</td><td>${pct(r.completion_rate)}</td><td>${r.avg_watch_seconds==null?'—':r.avg_watch_seconds.toFixed(1)}</td><td>${pct(r.share_rate)}</td><td>${pct(r.save_rate)}</td></tr>`).join('')+'</tbody></table>';
}

async function poll() {
  if(polling) return;
  polling=true;
  const epoch=statusEpoch;
  try {
    const response = await api('/api/status');
    if(response._http!==200) throw new Error(response.message);
    if(epoch!==statusEpoch)return;
    st=response;showStatus();
  } catch(e) {
    $('step').textContent='Sunucuya ulaşılamıyor · yeniden deneniyor';
    $('dot').className='dot err';
    $('saveState').textContent=edited?'Düzenlemeler tarayıcıda saklanıyor':'Bağlantı kesildi';
  } finally { polling=false; }
}
async function save() {
  if(!draft) return false;
  if(lexiconError) { notify(lexiconError); return false; }
  const savedJSON=JSON.stringify(draft);
  let res;
  try {res=await api('/api/save',{scenes:JSON.parse(savedJSON),base_revision:baseRevision});}
  catch(e) {notify('Kaydedilemedi: '+e.message+' Düzenlemelerin tarayıcıda korunuyor.');return false;}
  if(res._http!==200) {
    notify(res._http===409 ? 'Başka bir sekme daha yeni bir sürüm kaydetti. Yerel düzenlemelerin korunuyor. Taslağının tamamını indirip sunucudaki sürüme geçebilirsin.' : (res.errors||[]).join('\n')||res.message||'Kaydedilemedi.');
    if(res._http===409) conflictActions();
    return false;
  }
  baseRevision=res.draft_revision??res.revision??baseRevision;
  if(JSON.stringify(draft)===savedJSON) {edited=false;forget();draftKey='';reviewKey='';}
  else remember();
  await poll();updateButtons();
  if(!edited) notify('Taslak kaydedildi.',false);
  return !edited;
}

$("btnWrite").onclick = async () => {
  const idea = $("idea").value.trim();
  if (!idea) { $("idea").focus(); return; }
  if (draft && edited && !confirm("Kaydedilmemiş düzenlemeler kaybolacak. Devam edilsin mi?")) return;
  const res = await api("/api/write", {idea: $("studioMotion")?.checked ? "[Hareketli Kömür] "+idea : idea, voice: $("studioIdeaVoiceName").value});
  if (res.ok) {edited=false;forget();draftKey='';reviewKey='';setArea('story');} else notify(res.message);
  poll();
};

$("btnRewrite").onclick = async () => {
  if (!confirm("Senaryo aynı fikirle baştan yazılsın mı? Ekrandaki düzenlemeler kaybolur.")) return;
  const res = await api("/api/rewrite", {});
  if (res.ok) {edited=false;forget();draftKey='';reviewKey='';} else notify(res.message || "Önce bir fikir yazıp 'Senaryo yaz'a bas.");
  poll();
};

$("btnSave").onclick = save;

async function preview(newTake) {
  if (edited && !(await save())) return;  // değiştirilen ton/metin önizlemeye girsin
  const first = Number($("previewStart").value), last = Number($("previewEnd").value);
  if (first > last) { notify("Son sahne ilk sahneden önce olamaz."); return; }
  const res = await api("/api/preview", {mode:$("previewMode").value, start_scene:first, end_scene:last+1, new_take:newTake});
  if (!res.ok) notify(res.message);
  poll();
}
$("btnPreview").onclick = () => preview(false);
$("btnNewTake").onclick = () => preview(true);

let localVoiceOptions = null;
let localVoiceLoading = false;
let localVoiceWorking = false;
let voicePreferenceWrite = Promise.resolve();
const globalVoiceSelectors = ["localVoiceName", "foyVoiceName", "seyloriVoiceName", "studioIdeaVoiceName"];

function refreshLocalVoiceForm() {
  const source = $("localVoiceSource");
  const hasDraft = Boolean(draft?.scenes?.length);
  source.options[1].disabled = !hasDraft;
  if (!hasDraft && source.value === "draft") source.value = "text";
  const usesDraft = source.value === "draft";
  $("localVoiceTextBox").classList.toggle("hidden", usesDraft);
  $("localVoiceText").disabled = usesDraft;
  $("btnLocalVoice").disabled = !localVoiceOptions?.available || localVoiceWorking;
}

function rememberVoicePreference(voice) {
  if (!voice) return;
  if (localVoiceOptions) localVoiceOptions.default_voice = voice;
  for (const id of globalVoiceSelectors) $(id).value = voice;
  voicePreferenceWrite = voicePreferenceWrite.then(async () => {
    const result = await api("/api/local-voice/preference", {voice});
    if (!result.ok) throw new Error(result.message);
  }).catch(error => notify(error.message));
}

async function loadLocalVoices() {
  if (localVoiceLoading || localVoiceOptions?.available || localVoiceWorking) return;
  localVoiceLoading = true;
  const message = $("localVoiceStatus");
  if (!localVoiceOptions) message.textContent = "VoiceStudio bağlantısı kontrol ediliyor…";
  try {
    const options = await api("/api/local-voice");
    if (options._http !== 200) throw new Error("VoiceStudio durumu okunamadı.");
    if (!localVoiceOptions) {
      for (const id of [...globalVoiceSelectors, "draftVoiceName"]) {
        const select = $(id);
        select.replaceChildren();
        for (const [gender, label] of [["male", "Erkek sesleri"], ["female", "Kadın sesleri"]]) {
          const group = document.createElement("optgroup");
          group.label = label;
          for (const voice of options.voices.filter(item => item.gender === gender)) {
            group.append(new Option(voice.name, voice.name));
          }
          select.append(group);
        }
        select.value = (id === "draftVoiceName" && draft?.voice) || options.default_voice;
      }
    }
    localVoiceOptions = options;
    $("localVoiceName").disabled = !options.available;
    $("localVoiceText").maxLength = options.text_limit;
    message.textContent = options.available ? "" : "VoiceStudio bağlantısı bekleniyor.";
  } catch (error) {
    message.textContent = error.message;
  } finally {
    localVoiceLoading = false;
    refreshLocalVoiceForm();
    updateButtons();
  }
}

for (const id of globalVoiceSelectors) {
  $(id).onchange = event => rememberVoicePreference(event.target.value);
}
$("draftVoiceName").onchange = event => {
  if (!draft) return;
  draft.voice = event.target.value;
  dirty();
  rememberVoicePreference(draft.voice);
};

$("localVoiceSource").onchange = refreshLocalVoiceForm;
$("localVoiceForm").onsubmit = async event => {
  event.preventDefault();
  if (localVoiceWorking || !localVoiceOptions?.available) return;
  const voice = $("localVoiceName").value;
  const payload = {voice};
  if ($("localVoiceSource").value === "draft" && draft?.scenes?.length) {
    payload.draft = {
      scenes: draft.scenes.map(scene => ({text: scene.text ?? "", say: scene.say ?? ""})),
      pronunciations: draft.pronunciations ?? {},
    };
  } else {
    payload.text = $("localVoiceText").value;
  }
  const message = $("localVoiceStatus");
  localVoiceWorking = true;
  refreshLocalVoiceForm();
  message.textContent = voice + " için ses hazırlanıyor…";
  try {
    const result = await api("/api/local-voice", payload);
    if (!result.ok) throw new Error(result.message);
    $("localVoiceAudio").src = result.url;
    $("localVoiceDownload").href = result.url;
    $("localVoiceDownload").download = "Komur-" + result.voice + ".wav";
    $("localVoiceResult").classList.remove("hidden");
    message.textContent = result.voice + " hazır.";
  } catch (error) {
    message.textContent = error.message;
  } finally {
    localVoiceWorking = false;
    refreshLocalVoiceForm();
  }
};


$("btnRender").onclick = async () => {
  if (edited && !(await save())) return;
  if (st && (st.errors || []).length) { notify("Kural hataları var; önce düzelt."); return; }
  if (st && st.rendered_before &&
      !confirm("Bu videonun çıktısı yeniden yazılacak. Devam?")) return;
  const res = await api("/api/render", {});
  if (!res.ok) notify(res.message);
  poll();
};

$("btnFolder").onclick = () => api("/api/open-folder", {});
$('metricRecord').onchange=()=>metricForm((st.engagement?.records||[]).find(r=>r.id===$('metricRecord').value)||{});
$('btnMetric').onclick=async()=>{
  const record={platform:$('metric-platform').value};if($('metricRecord').value)record.id=$('metricRecord').value;
  for(const key of Object.keys(metricLabels)){const v=$('metric-'+key).value.trim();if(v)record[key]=['slug','test_id','variant'].includes(key)?v:Number(v);}
  const res=await api('/api/measurements',{record});if(!res.ok){$('metricMessage').textContent=res.message;return;}
  metricKey='';await poll();$('metricRecord').value=res.record.id;$('metricMessage').textContent='Ölçüm kaydedildi.';
};
metricForm();



function renderSceneNav() {
  if(!draft)return;
  $('sceneCount').textContent=draft.scenes.length+' sahne';
  const box=$('sceneNav');box.innerHTML='';
  draft.scenes.forEach((s,i)=>{
    const b=document.createElement('button');b.setAttribute('aria-current',String(i===selectedScene));b.setAttribute('aria-label',(i+1)+'. sahne: '+(s.head||[]).join(' '));
    b.innerHTML=`<small>${String(i+1).padStart(2,'0')} / ${esc(s.beat||s.id)}</small><span>${esc((s.head||[]).join(' ')||s.text||'Yeni sahne')}</span>`;
    b.onclick=()=>{selectedScene=i;renderScenes();};
    b.onkeydown=e=>{if(['ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();selectedScene=Math.max(0,Math.min(draft.scenes.length-1,i+(['ArrowDown','ArrowRight'].includes(e.key)?1:-1)));renderScenes();$('sceneNav').children[selectedScene]?.focus();}};
    box.append(b);
  });
}
function uniqueSceneId(prefix='sahne') {let n=1;while(draft.scenes.some(s=>s.id===prefix+'-'+n))n++;return prefix+'-'+n;}
function sceneStructureChanged(){syncHook();dirty();renderScenes();renderRanges();renderStory();}
function moveScene(i,offset){const j=i+offset;if(j<0||j>=draft.scenes.length)return;[draft.scenes[i],draft.scenes[j]]=[draft.scenes[j],draft.scenes[i]];selectedScene=j;sceneStructureChanged();}
function stageFields(scene){
  const box=document.createElement('details');const summary=document.createElement('summary');summary.textContent='Dekor, nesne ve oyunculuk';box.append(summary);
  const body=document.createElement('div');box.append(body);
  const labels={space:'Uzay',desk:'Masa',street:'Sokak',workshop:'Atölye',abstract:'Soyut',rocket:'Roket',wall:'Duvar',lamp:'Lamba',phone:'Telefon',file:'Dosya',box:'Kutu',balloon:'Balon',battery:'Pil',magnet:'Mıknatıs',gear:'Dişli',scale:'Terazi',globe:'Dünya',none:'Yok',enter:'Sahneye gir',inspect:'İncele',point:'İşaret et',try:'Dene',react:'Tepki ver',resolve:'Sonuca bağla',curious:'Meraklı',thinking:'Düşünceli',surprised:'Şaşkın',pleased:'Memnun',serious:'Ciddi',wide:'Geniş',medium:'Orta',close:'Yakın'};
  const fallback={sets:['space','desk','street','workshop','abstract'],props:['rocket','wall','lamp','phone','file','box','balloon','none'],actions:['enter','inspect','point','try','react','resolve'],emotions:['curious','thinking','surprised','pleased','serious'],shots:['wide','medium','close']};
  function draw(){body.innerHTML='';body.append(selectField('Sahne yönetimi',[['','Eski yerleşimi koru'],['on','Dekor ve oyunculuğu düzenle']],scene.stage?'on':'',v=>{if(v)scene.stage={set:'desk',prop:'none',action:'inspect',emotion:'curious',shot:'medium'};else delete scene.stage;draw();}));if(!scene.stage)return;
    const grid=document.createElement('div');grid.className='two';body.append(grid);
    for(const [key,label,optionKey] of [['set','Dekor','sets'],['prop','Nesne','props'],['action','Eylem','actions'],['emotion','İfade','emotions'],['shot','Kadraj','shots']]){
      const raw=st.direction_options?.[optionKey]||fallback[optionKey];
      const values=Array.isArray(raw)?raw.map(x=>typeof x==='string'?[x,labels[x]||x]:[x.id||x.value,x.name||x.label||labels[x.id]||x.id]):Object.entries(raw).map(([id,name])=>[id,typeof name==='string'?name:name.label||name.name||labels[id]||id]);
      grid.append(selectField(label,values,scene.stage[key],v=>scene.stage[key]=v));
    }
    for(const [key,label] of [['at_word','Eylemin başladığı kelime'],['reveal_word','Cevabın açıldığı kelime']]){
      const f=field(label+' (isteğe bağlı)',scene.stage[key],v=>{if(v.trim())scene.stage[key]=Number(v);else delete scene.stage[key];});const input=f.querySelector('input');input.type='number';input.min='1';input.step='1';grid.append(f);
    }
    const continuity=document.createElement('div');continuity.className='two';
    continuity.append(field('Devam eden nesne kimliği (isteğe bağlı)',scene.stage.object_id,v=>{if(v.trim())scene.stage.object_id=v.trim();else delete scene.stage.object_id;}));
    continuity.append(selectField('Nesnenin durumu',[['','Önceki sahneden sürdür'],['reset','Bu sahnede sıfırdan başlat']],scene.stage.reset?'reset':'',v=>{if(v)scene.stage.reset=true;else delete scene.stage.reset;}));body.append(continuity);
    body.append(field('Kadraj değişiminin gerekçesi (isteğe bağlı)',scene.stage.camera_reason,v=>{if(v.trim())scene.stage.camera_reason=v;else delete scene.stage.camera_reason;}));
    const help=document.createElement('p');help.className='sub';help.textContent='Aynı nesne kimliği, dekor ve nesne türü ardışık sahnelerde durumu korur. Kimliği küçük harf ve tireyle yaz; örn. komurun-balonu.';body.append(help);
    body.append(field('Sahne içi kısa yazı (isteğe bağlı)',scene.stage.caption,v=>{if(v.trim())scene.stage.caption=v;else delete scene.stage.caption;}));
    body.append(selectField('Hikâye anı ses tasarımı',[['','Özel vurgu yok'],['quiet','Bu anda müziği sakinleştir'],['contact','Nesne teması'],['reveal','Cevap / sonuç vurgusu']],scene.sound?.quiet?'quiet':scene.sound?.accent||'',v=>{if(v==='quiet')scene.sound={quiet:true};else if(v)scene.sound={accent:v};else delete scene.sound;draw();}));
    if(scene.sound?.accent){const cue=field('Ses vurgusunun başladığı kelime (isteğe bağlı)',scene.sound.at_word,v=>{if(v.trim())scene.sound.at_word=Number(v);else delete scene.sound.at_word;});const input=cue.querySelector('input');input.type='number';input.min='1';input.step='1';body.append(cue);}
  }draw();return box;
}
function renderRecommendedWorlds(){
  const box=$('recommendedWorlds');box.innerHTML='';
  const recommended=st.brand?.recommended_worlds||[];
  for(const rec of recommended){const id=typeof rec==='string'?rec:rec.id;const world=(st.worlds||[]).find(w=>w.id===id);if(!world)continue;const b=document.createElement('button');b.className='ghost';b.textContent=world.name+' · önerilen';b.onclick=()=>{draft.world=id;$('world').value=id;dirty();renderWorldPreview();};box.append(b);}
}
function renderReadiness(){
  const r=st.readiness;if(!r)return;
  $('readinessCount').textContent=edited?'Kaydedilen sürüm':(r.checks||[]).filter(c=>c.state==='pass').length+'/'+(r.checks||[]).length;
  $('readinessStats').innerHTML=`<span>${esc(r.word_count??'—')} kelime</span><span>≈ ${esc(r.estimated_seconds??'—')} sn</span>`;
  $('readinessChecks').innerHTML=(r.checks||[]).map(c=>`<div class="check-row ${c.state==='pass'?'':'warn'}"><span aria-label="${c.state==='pass'?'Geçti':'Gözden geçir'}">${c.state==='pass'?'✓':'↗'}</span><span>${esc(c.label)}</span></div>`).join('');
  $('readinessNotes').innerHTML=(r.notes||[]).map(n=>`<div class="check-note">${n.scene?'<strong>'+esc(n.scene)+' · </strong>':''}${esc(n.message)}</div>`).join('');
}
function renderHistory(){
  const revisions=st.history?.revisions||[];const key=JSON.stringify([revisions,BUSY.includes(st.state)]);if(key===historyKey)return;historyKey=key;
  const box=$('historyList');box.innerHTML='';
  if(!revisions.length){box.textContent='Henüz kaydedilmiş önceki sürüm yok.';return;}
  revisions.forEach(r=>{const row=document.createElement('div');const label=document.createElement('span');label.textContent=r.title||r.slug||r.id;const time=document.createElement('small');const date=new Date(typeof r.created==='number'?r.created*1000:r.created);time.textContent=Number.isNaN(date.getTime())?String(r.created||''):date.toLocaleString('tr-TR');label.append(time);const b=document.createElement('button');b.className='ghost';b.textContent='Geri yükle';b.disabled=BUSY.includes(st.state);b.onclick=async()=>{if(edited&&!confirm('Yerel düzenlemelerin yerine bu kayıt yüklensin mi?'))return;const res=await api('/api/restore',{id:r.id});if(!res.ok){notify(res.message||(res.errors||[]).join('\n'));return;}edited=false;forget();draftKey='';reviewKey='';await poll();notify('Taslak sürümü geri yüklendi.',false);};row.append(label,b);box.append(row);});
}
const originalRenderTakes=renderTakes;
renderTakes=function(){
  originalRenderTakes();if(!draft)return;
  const takes=st.preview?.takes||[];const voiceEdited=speechChanged();
  const key=JSON.stringify([takes,draft.voice_take,voiceEdited]);if(key===takeKey)return;takeKey=key;
  const box=$('takeCards');box.innerHTML='';
  if(voiceEdited){const p=document.createElement('p');p.className='sub';p.textContent='Güncel metinle eşleşen okumaları görmek için taslağı kaydet.';box.append(p);return;}
  if(!takes.length){const p=document.createElement('p');p.className='sub';p.textContent='Bu metin ve anlatıcı için saklanan okuma yok. Önizleme ile yerel kayıt oluşturabilirsin.';box.append(p);return;}
  const summary=document.createElement('p');summary.className='sub';summary.textContent=takes.length+' saklanan okuma';box.append(summary);
  for(const t of takes){const card=document.createElement('article');card.className='take-card'+(draft.voice_take===t.id?' selected':'');const header=document.createElement('header');const title=document.createElement('strong');title.textContent=t.label||'Saklanan okuma';const b=document.createElement('button');b.className='ghost';b.textContent=draft.voice_take===t.id?'Render için seçili':'Bu okumayı seç';b.onclick=()=>{draft.voice_take=t.id;dirty();renderTakes();};header.append(title,b);const audio=document.createElement('audio');audio.controls=true;audio.preload='none';audio.src='/voice-take/'+encodeURIComponent(t.id)+'.mp3';audio.setAttribute('aria-label',(t.label||'Saklanan okuma')+' · ham kayıt');audio.onplay=()=>document.querySelectorAll('audio').forEach(a=>{if(a!==audio)a.pause();});const hint=document.createElement('p');hint.className='sub';hint.textContent='Ham kayıt';card.append(header,audio,hint);box.append(card);}
};
const originalRenderPost=renderPost;
renderPost=function(){
  originalRenderPost();
  const target=$('publishAdvancedPost')||$('post');
  if(target===$('publishAdvancedPost'))target.innerHTML='';
  const modeWrap=document.createElement('div');modeWrap.className='field';
  const ml=document.createElement('label');ml.textContent='Kapak türü';
  const sel=document.createElement('select');
  sel.id='select-'+(++fieldId);ml.htmlFor=sel.id;
  for(const [val,lbl] of [['poster','Özel poster kapak (altyazısız)'],['frame','Video karesi (saniye)']]){
    const o=document.createElement('option');o.value=val;o.textContent=lbl;sel.append(o);
  }
  sel.value=draft.cover_mode||'frame';
  sel.onchange=()=>{draft.cover_mode=sel.value;dirty();};
  modeWrap.append(ml,sel);target.append(modeWrap);
  const f=field('Kapak karesi (saniye)',draft.cover_at??2.6,v=>{draft.cover_at=Number(v);});
  const input=f.querySelector('input');input.type='number';input.min='0';input.step='0.1';target.append(f);
  const vb=field('Ortak görsel dil (visual_bible · isteğe bağlı)',draft.visual_bible||'',v=>{draft.visual_bible=v;});
  target.append(vb);
  const retryBtn=document.createElement('button');retryBtn.type='button';retryBtn.className='ghost';
  retryBtn.textContent='Gemini görsellerini tekrar üret';
  retryBtn.onclick=async()=>{
    retryBtn.disabled=true;
    try{const res=await api('/api/visuals/retry',{});notify(res.message||'Tamamlandı.',!res.ok);await poll();}
    catch(e){notify(e.message);}finally{retryBtn.disabled=false;}
  };
  target.append(retryBtn);
};
function downloadDraft(){
  const url=URL.createObjectURL(new Blob([JSON.stringify(draft,null,2)],{type:'application/json;charset=utf-8'}));
  const a=document.createElement('a');a.href=url;a.download=(draft?.slug||'komur')+'-taslak.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function conflictActions(){
  const row=document.createElement('div');row.className='row';
  const download=document.createElement('button');download.className='ghost';download.textContent='Yerel taslağı JSON indir';download.onclick=downloadDraft;
  const server=document.createElement('button');server.className='ghost';server.textContent='Sunucudaki sürümü yükle';server.onclick=async()=>{
    if(!confirm('Yerel düzenlemeler kapatılacak. Korumak istiyorsan önce JSON taslağını indir. Sunucu sürümü yüklensin mi?'))return;
    edited=false;forget();storedDraft=null;draft=null;draftKey='';reviewKey='';$('recovery').classList.add('hidden');await poll();notify('Sunucudaki son taslak yüklendi.',false);
  };
  row.append(download,server);$('notice').append(row);
}
function publicationText(){const p=draft?.post||{};return [p.title||draft?.title||'',p.description||'',...Object.entries(p.tags||{}).map(([platform,tags])=>platform+': '+tags.join(' '))].join('\n\n');}
function sendVisual(action,time){$('visualFrame').contentWindow?.postMessage({type:'komur-preview',action,...(time===undefined?{}:{time})},location.origin);}
function visualClock(now){if(!visualPlaying)return;if(visualLastTick){const next=Math.min(Number($('visualSeek').max),Number($('visualSeek').value)+(now-visualLastTick)/1000);$('visualSeek').value=next;showVisualTime();if(next>=Number($('visualSeek').max)){visualPlaying=false;return;}}visualLastTick=now;visualTick=requestAnimationFrame(visualClock);}
function showVisualTime(){const v=Number($('visualSeek').value);$('visualTime').textContent=Math.floor(v/60)+':'+String(Math.floor(v%60)).padStart(2,'0');}
$('btnVisualPreview').onclick=async()=>{
  if(edited&&!(await save()))return;
  visualBusy=true;updateButtons();$('visualHint').textContent='Gerçek sahnelerden görsel taslak hazırlanıyor… Ses üretilmiyor.';
  try{const res=await api('/api/visual-preview',{});if(!res.ok)throw new Error(res.message||(res.errors||[]).join('\n'));
    const url=new URL(res.url,location.origin);if(url.origin!==location.origin)throw new Error('Önizleme adresi geçersiz.');
    visualPlaying=false;cancelAnimationFrame(visualTick);$('visualSeek').value='0';$('visualSeek').max=String(res.duration||1);showVisualTime();
    $('visualFrame').src=url.href;$('visualFrame').classList.remove('hidden');$('previewEmpty').classList.add('hidden');
    window.renderStoryboard?.(res.frames || []);
    $('visualHint').textContent='≈ '+fmt(res.duration||0)+' · Sessiz önizleme. Süre ve kelime zamanları tahminidir.';
    if(res.warnings?.length)$('visualHint').textContent+=' '+res.warnings.join(' ');
    ['btnPlayVisual','btnPauseVisual','visualSeek'].forEach(id=>$(id).disabled=false);
  }catch(e){notify('Görsel önizleme hazırlanamadı: '+e.message);$('visualHint').textContent='Önizleme oluşturulamadı. Hata giderildikten sonra tekrar deneyebilirsin.';}
  finally{visualBusy=false;updateButtons();}
};
$('btnPlayVisual').onclick=()=>{if(Number($('visualSeek').value)>=Number($('visualSeek').max)){$('visualSeek').value='0';sendVisual('seek',0);showVisualTime();}sendVisual('play');if(!visualPlaying){visualPlaying=true;visualLastTick=0;visualTick=requestAnimationFrame(visualClock);}};
$('btnPauseVisual').onclick=()=>{sendVisual('pause');visualPlaying=false;cancelAnimationFrame(visualTick);};
$('visualSeek').oninput=()=>{sendVisual('seek',Number($('visualSeek').value));showVisualTime();};
$('btnAddScene').onclick=()=>{const s={id:uniqueSceneId(),visual:'none',head:['YENİ SAHNE',''],text:'',say:''};if(draft.story)s.beat='proof';draft.scenes.splice(selectedScene+1,0,s);selectedScene++;sceneStructureChanged();};
$('btnJobLog').onclick=()=>{const open=$('log').classList.toggle('hidden')===false;$('btnJobLog').setAttribute('aria-expanded',String(open));};
$('btnRecover').onclick=()=>{if(!storedDraft?.draft)return;draft=structuredClone(storedDraft.draft);baseRevision=storedDraft.baseRevision??null;$('idea').value=storedDraft.idea||'';edited=true;draftKey=JSON.stringify(st.draft);selectedScene=0;$('review').classList.remove('hidden');renderReview();updateButtons();$('recovery').classList.add('hidden');notify('Yerel düzenlemeler kurtarıldı. Sunucu sürümü değiştiyse kayıt çakışması ayrıca bildirilir.',false);};
$('btnDismissRecovery').onclick=()=>{storedDraft=null;forget();$('recovery').classList.add('hidden');};
$('btnCopyPost').onclick=async()=>{try{await navigator.clipboard.writeText(publicationText());notify('Yayın metni panoya kopyalandı.',false);}catch(_){notify('Panoya erişilemedi. Metni indirerek alabilirsin.');}};
$('btnDownloadPost').onclick=()=>{const url=URL.createObjectURL(new Blob([publicationText()],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=(draft?.slug||'komur')+'-yayin.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
document.querySelectorAll('[data-area]').forEach(b=>b.onclick=()=>setArea(b.dataset.area));document.querySelectorAll('[data-go]').forEach(b=>b.onclick=()=>setArea(b.dataset.go));
window.addEventListener('beforeunload',e=>{if(edited){remember();e.preventDefault();e.returnValue='';}});
window.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();if(draft&&!$('btnSave').disabled)save();}});
window.addEventListener('unhandledrejection',e=>{notify('İşlem tamamlanamadı: '+(e.reason?.message||e.reason||'Bağlantıyı kontrol et.'));e.preventDefault();});
// Expose stable entry points for local smoke checks and integration tooling.
Object.assign(window,{poll,save,preview,setArea});
loadLocalVoices();poll();setInterval(poll,2000);
