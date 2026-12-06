/* Guided studio interactions. Ideas and proposals never start voice or save themselves. */
(() => {
  const steps=['idea','story','look','publish'];
  const words=text=>String(text||'').replace(/\[[^\[\]]*\]/g,'').replace(/[“”"]/g,'').trim().split(/\s+/).filter(Boolean);
  const node=(tag,text,cls)=>{const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;};
  const button=(label,action,cls='ghost')=>{const b=node('button',label,cls);b.type='button';b.onclick=action;return b;};
  const busy=()=>pending>0||visualBusy||uploading||!st||BUSY.includes(st.state)||st.preview?.state==='running'||st.ideas?.state==='running'||st.assistant?.state==='running'||['running','cancel_requested'].includes(st.studio?.job?.state);
  let ideaKey='',proposalKey='',dismissedProposal='',ideaMode='manual',assistantRequest=null;
  const selectedWords=new Map(),timingViews=new Map();

  function mode(value){
    ideaMode=value==='discover'?'discover':'manual';
    $('ideaManual')?.classList.toggle('hidden',ideaMode!=='manual');
    $('ideaDiscovery')?.classList.toggle('hidden',ideaMode!=='discover');
    document.querySelectorAll('[data-idea-mode]').forEach(b=>{const on=b.dataset.ideaMode===ideaMode;b.setAttribute('aria-selected',String(on));b.tabIndex=on?0:-1;});
    updateWorkflowButtons();
  }

  function updateWorkflowButtons(){
    const next=$('workflowNext'),back=$('workflowBack');if(!next||!back)return;
    const index=steps.indexOf(currentArea==='voice'?'look':currentArea),working=busy();
    const cost=st?.studio?.cost;
    const sameSpeech=draft&&st?.draft&&speechState(draft)===speechState(st.draft);
    const cached=!!cost?.cached&&sameSpeech;
    const labels=['Hikâyeyi yaz','Görünüm ve sese geç','Son kontrolü aç',cached?'Videoyu hazırla · kayıtlı ses':'Videoyu hazırla · ses üretilebilir'];
    next.textContent=labels[Math.max(0,index)];
    next.disabled=working||(index===0?!$('idea').value.trim():!draft)||(index===3&&$('btnRender').disabled);
    back.disabled=working||index<=0;
    $('workflowHint').textContent=working?'İşlem sürüyor. Açık hikâyen korunuyor.':index===0?(ideaMode==='discover'?'Bir fikir seç veya kendi fikrini yaz. Bu adım ses üretmez.':'Gemini hikâyeyi yazar. Ses bu adımda üretilmez.'):index===1?'Metni düzenle, sonra görünümü ve sesi seç.':index===2?'Sessiz prova ses kredisi kullanmaz. Ses dinleme düğmeleri ayrıca işaretlidir.':cached?'Mevcut uygun ses kaydı kullanılacak.':sameSpeech?'Üretim uygun kayıt bulamazsa yeni ses oluşturur ve ses kredisi kullanır.':'Metin veya ses yönü değişti. Kaydettikten sonra ses kaydı durumu yeniden kontrol edilir.';
    $('btnIdeas')&&($('btnIdeas').disabled=working);
    $('btnApplyPreset')&&($('btnApplyPreset').disabled=working||!draft||!$('narrationPreset').value);
    document.querySelectorAll('[data-workspace-action]').forEach(b=>b.disabled=working);
    document.querySelectorAll('[data-go]').forEach(b=>{if(['voice','look'].includes(b.dataset.go))b.setAttribute('aria-current',b.dataset.go===currentArea?'page':'false');});
  }

  async function ideaRequest(options={}){
    if(busy())return;
    $('ideaStatus').textContent='Gemini fikirleri hazırlıyor… Mevcut hikâyen değişmez.';
    try{
      const res=await api('/api/ideas/generate',{topic:$('ideaTopic').value.trim(),category:$('ideaCategory').value,style:$('ideaStyle').value,mode:'new',...options});
      if(!res.ok)throw new Error(res.message||'Fikir isteği başlatılamadı.');
      await poll();
    }catch(e){$('ideaStatus').textContent=e.message;notify(e.message);}
    finally{updateWorkflowButtons();}
  }

  function ideaCard(card,saved){
    const article=node('article',undefined,'idea-card');
    article.append(node('h3',card.title));
    if(typeof card.score==='number'){
      const scoreRow=node('div',undefined,'idea-score');
      const badge=node('span',card.score+'/10','idea-score-badge'+(card.score>=8?' high':card.score<=5?' low':''));
      badge.setAttribute('aria-label','Fikir puanı: '+card.score+' / 10');
      scoreRow.append(badge);
      if(card.score_reason){
        const reason=node('span',card.score_reason,'idea-score-reason');
        reason.title=card.score_reason;
        scoreRow.append(reason);
      }
      article.append(scoreRow);
    }
    article.append(node('p',card.summary));
    const details=node('div',undefined,'idea-card-meta');
    for(const [label,text] of [['Neden ilginç?',card.interest],['Açılış önerisi',card.hook],['Nasıl gösterilir?',card.visual]]){
      const part=node('div');part.append(node('strong',label),node('p',text));details.append(part);
    }
    article.append(details);
    const actions=node('div',undefined,'row idea-actions');
    const choose=button('Bu fikri kullan',()=>{
      $('idea').value=[card.title,card.summary,'Açılış önerisi: '+card.hook,'Görsel yaklaşım: '+card.visual,'Doğrulanmamış kaynak önerileri:\n'+(card.sources||[]).map(source=>source.title+' — '+source.url+(source.published?' (önerilen tarih: '+source.published+')':'')).join('\n'),'Bu fikir için kaynakları doğrula; doğrulanmamış iddiaları olmuş gibi yazma.'].join('\n\n');
      mode('manual');setArea('idea');$('idea').focus();updateWorkflowButtons();
      notify('Fikir yazı alanına taşındı. Hikâyeyi yaz düğmesiyle devam edebilirsin; açık taslağın korunuyor.',false);
    },'go');choose.dataset.workspaceAction='';actions.append(choose);
    const favorite=button(saved?'Kaydedilenlerden çıkar':'Sonra kullanmak için kaydet',async()=>{
      try{const res=await api('/api/ideas/favorite',{id:card.id,saved:!saved});if(!res.ok)throw new Error(res.message||'Fikir kaydedilemedi.');ideaKey='';await poll();}
      catch(e){notify(e.message);}
    });favorite.dataset.workspaceAction='';favorite.setAttribute('aria-pressed',String(saved));actions.append(favorite);
    const more=node('details',undefined,'idea-more');more.append(node('summary','Daha fazla'));
    const moreActions=node('div',undefined,'row idea-more-actions');
    for(const [label,requestMode] of [['Benzer fikirler','similar'],['Başka açıdan bak','angle']]){
      const b=button(label,()=>ideaRequest({mode:requestMode,seed_id:card.id}));b.dataset.workspaceAction='';moreActions.append(b);
    }
    more.append(moreActions);
    const sources=node('div',undefined,'idea-sources');sources.append(node('strong','Kaynak önerileri · doğrulanmadı'));
    sources.append(node('p','Bu bağlantılar Gemini’nin araştırma önerileridir. İddiaları senaryoya almadan önce kaynağından kontrol et.','sub'));
    for(const source of card.sources||[]){
      try{const url=new URL(source.url);if(!['http:','https:'].includes(url.protocol)||url.username||url.password)continue;
        const row=node('div',undefined,'row');
        const a=node('a',source.title||url.hostname);a.href=url.href;a.target='_blank';a.rel='noopener noreferrer';row.append(a);
        if(url.protocol==='https:'){
          const pull=button('Metni çek',()=>fetchSourceIntoIdea(url.href),'ghost');pull.dataset.workspaceAction='';row.append(pull);
        }
        sources.append(row);
        if(source.published)sources.append(node('small','Gemini’nin belirttiği tarih: '+source.published));
      }catch(_){}
    }
    if(!card.sources?.length)sources.append(node('p','Henüz kaynak bağlantısı yok. Bu fikir araştırma gerektirir.','sub'));
    more.append(sources);
    article.append(actions,more);
    return article;
  }

  function renderIdeas(){
    if(!$('ideaResults')||!st)return;
    const data=st.ideas||{};
    const key=JSON.stringify(data);if(key===ideaKey)return;ideaKey=key;
    $('ideaStatus').textContent=data.message||(data.state==='running'?'Fikirler hazırlanıyor…':'Bir konu seç veya boş bırakarak keşfet.');
    const saved=new Set((data.favorites||[]).map(c=>c.id));
    $('ideaResults').replaceChildren(...(data.cards||[]).map(c=>ideaCard(c,saved.has(c.id))));
    if(!data.cards?.length)$('ideaResults').append(node('p','Fikirler burada görünecek. “Bana 8 fikir öner” ile başlayabilirsin.','release-empty'));
    $('ideaFavorites').replaceChildren(...(data.favorites||[]).map(c=>ideaCard(c,true)));
    if(!data.favorites?.length)$('ideaFavorites').append(node('p','Kaydettiğin fikirler sonraki ziyaretinde de burada kalır.','release-empty'));
  }

  function appendSceneAssistant(card,s,index){
    const section=node('section',undefined,'scene-assistant');section.setAttribute('aria-label','Sahne için Gemini önerileri');
    const actions=node('div',undefined,'row');
    for(const [label,action] of [['Cümleyi doğallaştır','naturalize'],...(index===0?[['Açılışı güçlendir','hook']]:[]),['Görsel öner','visual']]){
      const b=button(label,async()=>{
        if(busy())return;
        try{assistantRequest={action,sceneId:s.id,draft:JSON.stringify(draft)};const res=await api('/api/assistant',{action,scene_id:s.id,draft:JSON.parse(assistantRequest.draft)});if(!res.ok)throw new Error(res.message||'Öneri hazırlanamadı.');dismissedProposal='';proposalKey='';await poll();}
        catch(e){notify(e.message);}
      });b.dataset.workspaceAction='';actions.append(b);
    }
    section.append(actions,node('p','Gemini değişiklik önerir; uygulamadan önce karşılaştırırsın. Ses üretilmez.','sub'));
    const proposal=node('div');proposal.id='sceneProposal';proposal.setAttribute('aria-live','polite');section.append(proposal);card.append(section);
    proposalKey='';renderAssistantProposal();
  }

  function renderAssistantProposal(){
    const box=$('sceneProposal');if(!box)return;
    const data=st?.assistant||{},proposal=data.proposal;
    const key=JSON.stringify([data,draft,edited,baseRevision,busy()]);if(key===proposalKey)return;proposalKey=key;box.replaceChildren();
    if(data.state==='running'){box.append(node('p','Gemini sahne önerisini hazırlıyor…','sub'));return;}
    if(data.state==='error'){box.append(node('p',data.message||'Öneri hazırlanamadı. Mevcut sahnen değişmedi.','err'));return;}
    if(!proposal||proposal.scene_id!==draft?.scenes?.[selectedScene]?.id||JSON.stringify(proposal)===dismissedProposal)return;
    const current=draft.scenes[selectedScene];
    const contextMatches=()=>assistantRequest?.action===proposal.action&&assistantRequest?.sceneId===proposal.scene_id&&JSON.stringify(draft)===assistantRequest.draft||!edited&&proposal.draft_revision===baseRevision;
    const stale=JSON.stringify(current)!==JSON.stringify(proposal.original_scene)||!contextMatches();
    const panel=node('div',undefined,'assistant-proposal');panel.append(node('h4','Öneriyi karşılaştır'));
    if(proposal.action==='visual'){
      panel.append(node('strong','Şu an'),node('p',current.support?.alt||current.visual_plan?.prompt||'Bu sahnede görsel planı yok.'),node('strong','Öneri'),node('p',proposal.scene?.visual_plan?.prompt||proposal.scene?.support?.alt||'Yeni sahne görseli'));
    }else{panel.append(node('strong','Şu an'),node('p',proposal.original_scene?.text),node('strong','Öneri'),node('p',proposal.scene?.text));}
    if(proposal.why)panel.append(node('p',proposal.why,'sub'));
    for(const warning of proposal.warnings||[])panel.append(node('p',warning,'sub'));
    if(stale)panel.append(node('p','Öneri hikâyenin başka bir sürümü için hazırlandı. Yeni bir öneri iste; düzenlemen korunuyor.','warn'));
    const row=node('div',undefined,'row');
    const apply=button('Öneriyi uygula',()=>{
      const now=draft.scenes.find(scene=>scene.id===proposal.scene_id);
      if(!now||JSON.stringify(now)!==JSON.stringify(proposal.original_scene)||!contextMatches()){notify('Hikâye bu öneriden sonra değişti. Yeni bir öneri iste.');return;}
      if(busy())return;
      const index=draft.scenes.indexOf(now),before=now.text,previousTake=draft.voice_take;
      draft.scenes[index]=structuredClone(proposal.scene);
      if(before!==proposal.scene.text)delete draft.voice_take;
      if(index===0)syncHook();
      const appliedSnapshot=JSON.stringify(draft);
      dismissedProposal=JSON.stringify(proposal);dirty();renderScenes();renderStory();renderRanges();
      notify('Öneri taslağına uygulandı. Geri alabilir veya kaydedebilirsin.',false);
      const undo=button('Bu öneriyi geri al',()=>{
        const active=draft.scenes.find(scene=>scene.id===proposal.scene_id);
        if(!active||JSON.stringify(draft)!==appliedSnapshot){notify('Hikâye yeniden değişti; son düzenlemeni ezmemek için geri alınmadı.');return;}
        draft.scenes[draft.scenes.indexOf(active)]=structuredClone(proposal.original_scene);if(index===0)syncHook();dirty();renderScenes();renderStory();renderRanges();notify('Öneri geri alındı.',false);
        if(previousTake)draft.voice_take=previousTake;else delete draft.voice_take;dirty();renderTakes();
      });$('notice').append(undo);
    },'go');apply.disabled=stale||busy();row.append(apply,button('Vazgeç',()=>{dismissedProposal=JSON.stringify(proposal);box.replaceChildren();}));panel.append(row);box.append(panel);
  }

  function appendWordTiming(card,s){
    const details=node('details',undefined,'word-timing section');details.append(node('summary','Hareketleri konuşmaya bağla'));
    const note=node('p','Bir kelime seç, sonra o kelimede ne olacağını işaretle.','sub'),picks=node('div',undefined,'word-picks');picks.setAttribute('aria-label','Konuşma kelimeleri');
    const select=node('select');select.id='timing-'+s.id;const label=node('label','Seçtiğim kelimede');label.htmlFor=select.id;
    for(const [value,text] of [['show','Görseli göster'],['reveal','Ayrıntıyı / cevabı aç'],...(s.stage?[['action','Kömür nesneyle etkileşsin']]:[]),['emphasis','Yazıda vurgula'],['pause','Doğal duraklamayı koru']]){const o=node('option',text);o.value=value;select.append(o);}
    const status=node('p',undefined,'sub');status.setAttribute('aria-live','polite');
    const apply=button('Bu kelimeye bağla',()=>{
      const index=selectedWords.get(s.id);if(!index)return;
      const type=select.value;
      if(type==='show'||type==='reveal'){
        if(!s.support&&!s.visual_plan&&!s.stage){notify('Önce bu sahne için görsel ekle veya Gemini’den görsel önerisi iste.');return;}
        const field=type==='show'?'at_word':'reveal_word';
        for(const target of [s.support,s.visual_plan,s.stage].filter(Boolean)){
          target[field]=index;
          if(type==='show'&&target.reveal_word<index)target.reveal_word=index;
          if(type==='reveal'&&(target.at_word||1)>index)target.at_word=index;
        }
      }else if(type==='action'){
        if(s.stage){s.stage.at_word=index;if(s.stage.reveal_word<index)s.stage.reveal_word=index;}
        else{notify('Kömür görselin geldiği ve cevabın açıldığı kelimelere tepki verir. Önce “Görseli göster” veya “Ayrıntıyı aç” seç.');return;}
      }else{const field=type==='emphasis'?'emphasis':'pause_after';const values=new Set(s[field]||[]);if(values.has(index))values.delete(index);else values.add(index);s[field]=[...values].sort((a,b)=>a-b);}
      dirty();draw();renderAssistantProposal();status.textContent='“'+words(s.text)[index-1]+'” kelimesine bağlandı. Sessiz provada kontrol edebilirsin.';
    });
    function draw(){
      const tokens=words(s.text),selected=selectedWords.get(s.id);if(selected>tokens.length)selectedWords.delete(s.id);
      picks.replaceChildren(...tokens.map((token,i)=>{const b=button(token,()=>{selectedWords.set(s.id,i+1);draw();},'word-chip');b.setAttribute('aria-pressed',String(selectedWords.get(s.id)===i+1));b.setAttribute('aria-label',(i+1)+'. kelime: '+token);return b;}));
      apply.disabled=!tokens.length||!selectedWords.get(s.id)||busy();
      const target=s.support||s.visual_plan||s.stage||{};
      const cue=(value)=>tokens[value-1]?'“'+tokens[value-1]+'”':'Seçilmedi';
      status.textContent='Görsel: '+cue(target.at_word)+' · Ayrıntı: '+cue(target.reveal_word)+'. Vurgu yazı içindir; ses perdesini doğrudan değiştirmez.';
    }
    details.append(note,picks,label,select,apply,status);card.append(details);timingViews.set(s.id,draw);draw();
  }

  let queueKey='';
  function renderQueue(){
    const box=$('queueList');if(!box||!st)return;
    const slots=st.queue||[];
    const key=JSON.stringify(slots);if(key===queueKey)return;queueKey=key;
    box.replaceChildren();
    if(!slots.length){box.append(node('p','Henüz kuyruğa kaydedilmiş taslak yok.','release-empty'));return;}
    for(const slot of slots){
      const card=node('article',undefined,'idea-card');
      card.append(node('h3',slot.title),node('p',`${slot.slug||'taslak'} · ${slot.scene_count} sahne · ${slot.world} · ${slot.saved_at.slice(0,16).replace('T',' ')}`,'sub'));
      const row=node('div',undefined,'row');
      const load=button('Yükle',async()=>{
        if(busy())return;
        try{const res=await api('/api/queue/load',{id:slot.id});if(!res.ok)throw new Error(res.message||'Yüklenemedi.');queueKey='';notify(res.message,false);await poll();setArea('story');}
        catch(e){notify(e.message);}
      },'go');
      const del=button('Sil',async()=>{
        if(busy())return;
        try{const res=await api('/api/queue/delete',{id:slot.id});if(!res.ok)throw new Error(res.message||'Silinemedi.');queueKey='';notify(res.message,false);await poll();}
        catch(e){notify(e.message);}
      },'ghost');
      row.append(load,del);card.append(row);box.append(card);
    }
  }

  function renderWorkspace(){renderIdeas();renderAssistantProposal();renderQueue();updateWorkflowButtons();}
  $('btnQueueSave')&&($('btnQueueSave').onclick=async()=>{
    if(busy())return;
    if(edited&&!(await save()))return;
    try{const res=await api('/api/queue/save',{});if(!res.ok)throw new Error(res.message||'Kaydedilemedi.');queueKey='';notify(res.message,false);await poll();}
    catch(e){notify(e.message);}
  });
  $('btnFreePreview')&&($('btnFreePreview').onclick=async()=>{
    if(busy())return;
    if(edited&&!(await save()))return;
    const btn=$('btnFreePreview'),msg=$('freePreviewMsg'),audio=$('freePreviewAudio');
    btn.disabled=true;if(msg)msg.textContent='Ücretsiz taslak ses (Edge TTS) hazırlanıyor…';
    try{
      const res=await api('/api/preview-free',{});
      if(!res.ok)throw new Error(res.message||'Ücretsiz prova hazırlanamadı.');
      if(msg)msg.textContent=res.message;
      if(audio){audio.src=res.url;audio.classList.remove('hidden');audio.load();audio.play().catch(()=>{});}
      notify(res.message,false);
    }catch(e){if(msg)msg.textContent=e.message;notify(e.message);}
    finally{btn.disabled=false;}
  });
  Object.assign(window,{updateWorkflowButtons,renderWorkspace,appendSceneAssistant,appendWordTiming,renderAssistantProposal,refreshWordTiming:s=>timingViews.get(s.id)?.()});
  $('workflowBack')&&($('workflowBack').onclick=()=>{const index=steps.indexOf(currentArea==='voice'?'look':currentArea);if(index>0)setArea(steps[index-1]);});
  $('workflowNext')&&($('workflowNext').onclick=async()=>{
    if(busy())return;
    const index=steps.indexOf(currentArea==='voice'?'look':currentArea);
    if(index===0){$('btnWrite').click();return;}
    if(edited&&!(await save()))return;
    if(index===3){$('btnRender').click();return;}
    setArea(steps[index+1]);$('workspace').focus();
  });
  document.querySelectorAll('[data-idea-mode]').forEach(b=>{
    b.onclick=()=>mode(b.dataset.ideaMode);
    b.onkeydown=e=>{if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){e.preventDefault();mode(e.key==='Home'?'manual':e.key==='End'?'discover':ideaMode==='manual'?'discover':'manual');document.querySelector('[data-idea-mode="'+ideaMode+'"]')?.focus();}};
  });
  async function fetchSourceIntoIdea(explicitUrl){
    const input=$('sourceUrl'),status=$('sourceFetchStatus'),btn=$('btnFetchSource');
    const url=String(explicitUrl||(input?input.value:'')).trim();
    if(!url){if(status)status.textContent='Önce bir HTTPS kaynak adresi yapıştır.';return;}
    if(btn)btn.disabled=true;
    if(status)status.textContent='Kaynak okunuyor…';
    try{
      const res=await api('/api/source/fetch',{url});
      if(!res.ok)throw new Error(res.message||'Kaynak okunamadı.');
      const cur=$('idea').value.trim();
      $('idea').value=(cur?cur+'\n\n':'')+res.brief;
      if(input&&!explicitUrl)input.value='';
      mode('manual');setArea('idea');updateWorkflowButtons();
      if(status)status.textContent='Eklendi: '+res.title+' ('+res.char_count+' karakter).';
      notify('Doğrulanmış kaynak özeti fikir alanına eklendi.',false);
    }catch(e){
      if(status)status.textContent=e.message;
      notify(e.message);
    }finally{if(btn)btn.disabled=false;}
  }

  $('btnIdeas')&&($('btnIdeas').onclick=()=>ideaRequest());
  $('btnFetchSource')&&($('btnFetchSource').onclick=()=>fetchSourceIntoIdea());
  $('idea').addEventListener('input',updateWorkflowButtons);
  $('narrationPreset')?.addEventListener('change',updateWorkflowButtons);
  $('btnApplyPreset')&&($('btnApplyPreset').onclick=()=>{
    const tone={curious:'merakli',calm:'sakin',energetic:'heyecanli'}[$('narrationPreset').value];if(!tone||!draft||busy())return;
    if(draft.scenes.some(s=>s.tone!==tone))delete draft.voice_take;
    draft.scenes.forEach(s=>s.tone=tone);dirty();renderScenes();$('presetHint').textContent='Ses yönü değiştirildi. Yeni ses üretilmedi; sonraki dinlemede yeni okuma gerekebilir.';
  });
  const toolsBtn=$('btnTools'),toolsDrawer=$('toolsDrawer'),toolsClose=$('btnToolsClose');
  if(toolsBtn&&toolsDrawer){
    toolsBtn.onclick=()=>{if(!toolsDrawer.open)toolsDrawer.showModal();};
    toolsClose&&(toolsClose.onclick=()=>toolsDrawer.close());
    toolsDrawer.addEventListener('click',e=>{
      const r=toolsDrawer.getBoundingClientRect();
      if(e.target===toolsDrawer&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom))toolsDrawer.close();
    });
    toolsDrawer.addEventListener('close',()=>toolsBtn.focus());
  }
  if(draft)renderScenes();mode('manual');renderWorkspace();
})();
