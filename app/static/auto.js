/* Üretim föyü: sunucu tarafı otomatik akış görünümü ve #studio geçişi. */
(() => {
  const byId = (id) => document.getElementById(id);
  const el = (tag, text, cls) => {
    const n = document.createElement(tag);
    if (text !== undefined) n.textContent = text;
    if (cls) n.className = cls;
    return n;
  };
  const fmtNum = (n) => Number(n || 0).toLocaleString("tr-TR");

  let lastStatus = null;
  let quotaData = null;
  let quotaLoadedForState = "";
  let busyReq = false;
  let forceIdle = false;
  let shownPreviewUrl = "";
  let shownVideoUrl = "";
  let lastIdeasKey = "";
  let shareState = {
    tiktok: { state: "idle", message: "", slug: "" },
    instagram: { state: "idle", message: "", slug: "" },
    youtube: { state: "idle", message: "", slug: "" },
  };
  let shareTimer = null;
  let sharePollInFlight = false;
  let shareLoadedForDoneSlug = "";

  function syncRoute() {
    const inStudio = location.hash === "#studio";
    byId("foy")?.classList.toggle("hidden", inStudio);
    byId("studioView")?.classList.toggle("hidden", !inStudio);
    document.body.classList.toggle("in-foy", !inStudio);
  }

  async function postJson(path, body = {}) {
    busyReq = true;
    try {
      const r = await fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      let data = {};
      try {
        data = await r.json();
      } catch (_) {
        data = { ok: false, message: "Sunucudan geçerli yanıt alınamadı." };
      }
      data._http = r.status;
      return data;
    } finally {
      busyReq = false;
    }
  }

  async function fetchQuota() {
    try {
      const r = await fetch("/api/auto/quota", { cache: "no-store" });
      if (r.ok) quotaData = await r.json();
    } catch (_) {
      quotaData = { state: "unknown", remaining: null, message: "Kalan kredi okunamadı." };
    }
    renderQuotaBar();
    if (lastStatus) renderFoy(lastStatus);
  }

  function renderQuotaBar() {
    const box = byId("foyQuota");
    if (!box) return;
    box.replaceChildren();
    if (!quotaData) {
      box.textContent = "ElevenLabs kredisi kontrol ediliyor…";
      return;
    }
    if (quotaData.state === "known" && typeof quotaData.remaining === "number") {
      box.append(
        document.createTextNode("ElevenLabs "),
        el("b", fmtNum(quotaData.remaining), "foy-num"),
        document.createTextNode(" karakter kaldı"),
      );
    } else {
      box.textContent = "ElevenLabs kredisi okunamadı";
    }
  }

  function videoNumberLabel(slug) {
    const m = /^(\d+)-/.exec(String(slug || ""));
    return m ? `Video ${parseInt(m[1], 10)}` : "Yeni video";
  }

  function stateLabel(state) {
    return (
      {
        writing: "hazırlanıyor",
        preview: "prova hazırlanıyor",
        awaiting_voice: "sesini bekliyor",
        rendering: "üretiliyor",
        done: "hazır",
        blocked: "düzeltme bekliyor",
        error: "hata",
        cancelled: "durduruldu",
      }[state] || ""
    );
  }

  function historyEntry(history, step) {
    const rows = (history || []).filter((h) => h.step === step);
    return rows.length ? rows[rows.length - 1] : null;
  }

  function publicationTextFrom(draft) {
    const p = draft?.post || {};
    const parts = [
      p.title || draft?.title || "",
      p.description || "",
      ...Object.entries(p.tags || {}).map(([platform, tags]) =>
        platform + ": " + (Array.isArray(tags) ? tags.join(" ") : String(tags || "")),
      ),
    ].filter(Boolean);
    return parts.join("\n\n");
  }

  function videoUrlFrom(st) {
    const raw = st?.video;
    if (raw) {
      const name = String(raw).split(/[\\/]/).pop();
      if (name) return "/video/" + encodeURIComponent(name);
    }
    const slug = st?.draft?.slug;
    if (slug) return "/video/" + encodeURIComponent(slug + ".mp4");
    return "";
  }

  async function startAuto(ideaText) {
    const idea = String(ideaText || "").trim();
    if (!idea) {
      byId("foyIdleStatus").textContent = "Önce bir fikir yaz veya listeden seç.";
      byId("foyIdea")?.focus();
      return;
    }
    if (typeof edited !== "undefined" && edited) {
      if (!confirm("Kaydedilmemiş düzenlemeler kaybolacak. Devam edilsin mi?")) return;
    }
    byId("foyIdleStatus").textContent = "Akış başlatılıyor…";
    const res = await postJson("/api/auto/start", { idea: byId("foyMotion")?.checked ? "[Hareketli Kömür] "+idea : idea });
    if (!res.ok) {
      byId("foyIdleStatus").textContent = res.message || "Akış başlatılamadı.";
      return;
    }
    forceIdle = false;
    byId("foyIdleStatus").textContent = "";
    await pollAuto();
  }

  function renderIdeas(ideas) {
    const box = byId("foyIdeaList");
    const status = byId("foyIdleStatus");
    if (!box || !ideas) return;
    const key = JSON.stringify([ideas.state, ideas.message, ideas.cards || []]);
    if (key === lastIdeasKey) return;
    lastIdeasKey = key;

    if (ideas.state === "running") {
      if (status) status.textContent = "Gemini fikirleri hazırlıyor…";
    } else if (ideas.state === "error" && ideas.message) {
      if (status) status.textContent = ideas.message;
    } else if (ideas.cards?.length && status && status.textContent.includes("hazırlıyor")) {
      status.textContent = "";
    }

    const cards = ideas.cards || [];
    box.classList.toggle("hidden", !cards.length);
    box.replaceChildren();
    for (const card of cards) {
      const item = el("article", undefined, "foy-idea-row");
      const head = el("div", undefined, "foy-idea-head");
      head.append(el("h2", card.title || "Fikir", "foy-serif foy-idea-title"));
      if (typeof card.score === "number") {
        head.append(el("span", `${card.score}/10`, "foy-idea-score foy-num"));
      }
      item.append(head);
      if (card.summary) item.append(el("p", card.summary, "foy-idea-summary"));
      const btn = el("button", "Bu fikirle başla", "foy-btn-ghost");
      btn.type = "button";
      btn.onclick = () => {
        const text = [card.title, card.summary, card.hook ? "Açılış: " + card.hook : ""]
          .filter(Boolean)
          .join("\n\n");
        startAuto(text);
      };
      item.append(btn);
      box.append(item);
    }
  }

  function buildStepRows(auto) {
    const state = auto.state;
    const step = auto.step;
    const hist = auto.history || [];
    const ideaHit = hist[0];
    const writeHit = historyEntry(hist, "writing");
    const prevHit = historyEntry(hist, "preview");
    const doneHit = historyEntry(hist, "done");

    const order = { writing: 1, preview: 2, awaiting_voice: 3, rendering: 4, done: 5 };
    const failed = state === "blocked" || state === "error" || state === "cancelled";
    const cur = order[state] || order[step] || 0;

    function rowState(idx, key) {
      if (state === "done") return "done";
      if (failed) {
        if (step === key || (key === "writing" && !step)) return "err";
        return idx < cur ? "done" : "later";
      }
      if (idx < cur) return "done";
      if (idx === cur) return "now";
      return "later";
    }

    const chars = Number(auto.characters || 0);
    let voiceNote = chars ? `Tahmini ${fmtNum(chars)} karakter` : "";
    if (state === "awaiting_voice") {
      if (auto.stale) {
        voiceNote = "Taslak değişmiş; onay öncesi prova yenilenmeli.";
      } else if (quotaData?.state === "known" && typeof quotaData.remaining === "number" && quotaData.remaining < chars) {
        voiceNote = `Tahmini ${fmtNum(chars)} karakter · kalan ${fmtNum(quotaData.remaining)} karakter yetmiyor.`;
      } else if (quotaData?.state === "unknown") {
        voiceNote = (voiceNote ? voiceNote + " · " : "") + "kalan kredi okunamadı";
      }
    }

    return [
      {
        status: state === "idle" ? "later" : "done",
        title: "Fikir seçildi",
        note: auto.idea ? auto.idea.slice(0, 110) : "",
        at: ideaHit?.at || "",
      },
      {
        status: rowState(1, "writing"),
        title: "Gemini yazdı, denetledi",
        note: writeHit && writeHit !== ideaHit ? writeHit.note : "",
        at: writeHit && writeHit !== ideaHit ? writeHit.at : "",
      },
      {
        status: rowState(2, "preview"),
        title: "Görseller ve sessiz prova",
        note: prevHit?.note || "",
        at: prevHit?.at || "",
      },
      {
        status: rowState(3, "awaiting_voice"),
        title: state === "awaiting_voice" ? "Seslendirme için onayın gerekiyor" : "Seslendirme onayı",
        note: voiceNote,
        at: "",
      },
      {
        status: rowState(4, "rendering"),
        title: "Render, kapak, açıklama",
        note: state === "done" ? doneHit?.note || "" : "",
        at: state === "done" ? doneHit?.at || "" : "",
      },
    ];
  }

  function renderMedia(st, auto) {
    const empty = byId("foyStageEmpty");
    const emptyLabel = byId("foyStageLabel");
    const frame = byId("foyPreviewFrame");
    const video = byId("foyVideo");
    const controls = byId("foyPreviewControls");

    if (auto.state === "done") {
      const vurl = videoUrlFrom(st);
      frame.classList.add("hidden");
      controls.classList.add("hidden");
      if (vurl) {
        empty.classList.add("hidden");
        video.classList.remove("hidden");
        if (shownVideoUrl !== vurl) {
          shownVideoUrl = vurl;
          video.src = vurl;
        }
      } else {
        video.classList.add("hidden");
        empty.classList.remove("hidden");
        emptyLabel.textContent = "Video hazır";
      }
      return;
    }

    video.classList.add("hidden");
    shownVideoUrl = "";
    const purl = auto.preview_url || "";
    if (purl && (auto.state === "awaiting_voice" || auto.state === "rendering" || auto.state === "blocked" || auto.state === "cancelled" || auto.state === "error")) {
      empty.classList.add("hidden");
      frame.classList.remove("hidden");
      controls.classList.remove("hidden");
      if (shownPreviewUrl !== purl) {
        shownPreviewUrl = purl;
        frame.src = purl;
      }
      return;
    }

    frame.classList.add("hidden");
    controls.classList.add("hidden");
    shownPreviewUrl = "";
    empty.classList.remove("hidden");
    emptyLabel.textContent =
      auto.state === "writing"
        ? "Senaryo ve görseller hazırlanıyor…"
        : auto.state === "preview"
          ? "Sessiz prova hazırlanıyor…"
          : "Sessiz prova yok";
  }

  function clearShareTimer() {
    if (shareTimer) {
      clearTimeout(shareTimer);
      shareTimer = null;
    }
  }

  function scheduleSharePoll() {
    clearShareTimer();
    const active =
      shareState.tiktok?.state === "working" ||
      shareState.instagram?.state === "working" ||
      shareState.youtube?.state === "working";
    if (active) {
      shareTimer = setTimeout(pollShare, 2000);
    }
  }

  async function pollShare() {
    if (sharePollInFlight) return;
    sharePollInFlight = true;
    clearShareTimer();
    try {
      const r = await fetch("/api/share/status", { cache: "no-store" });
      if (r.ok) {
        shareState = await r.json();
        if (lastStatus) renderActions(lastStatus, lastStatus.auto || {});
        renderSeyloriShare();
      }
    } catch (_) {
      // geçici ağ hatası; çalışır durumdaysa bir sonraki yoklamada tekrar denenir
    } finally {
      sharePollInFlight = false;
      scheduleSharePoll();
    }
  }

  async function startShare(platform, slug) {
    const label = platform === "tiktok" ? "TikTok" : platform === "instagram" ? "Instagram" : "YouTube";
    if (!slug) {
      shareState[platform] = { state: "error", message: "Video adı (slug) bulunamadı.", slug: "" };
      if (lastStatus) renderActions(lastStatus, lastStatus.auto || {});
      return;
    }
    shareState[platform] = { state: "working", message: `${label} hazırlanıyor…`, slug };
    if (lastStatus) renderActions(lastStatus, lastStatus.auto || {});
    let res;
    try {
      res = await postJson("/api/share/start", { platform, slug });
    } catch (_) {
      shareState[platform] = { state: "error", message: "Sunucuya ulaşılamadı", slug };
      if (lastStatus) renderActions(lastStatus, lastStatus.auto || {});
      await pollShare();
      return;
    }
    if (!res.ok) {
      shareState[platform] = { state: "error", message: res.message || `${label} başlatılamadı.`, slug };
      scheduleSharePoll();
      if (lastStatus) renderActions(lastStatus, lastStatus.auto || {});
      return;
    }
    await pollShare();
  }

  function renderActions(st, auto) {
    const box = byId("foyActions");
    const msg = byId("foyMsg");
    box.replaceChildren();
    const state = auto.state;
    const chars = Number(auto.characters || 0);
    const quotaShort =
      quotaData?.state === "known" && typeof quotaData.remaining === "number" && quotaData.remaining < chars;

    msg.textContent = auto.message || "";
    msg.className = "foy-msg" + (state === "blocked" || state === "error" ? " is-err" : "");

    if (state === "writing" || state === "preview" || state === "rendering") {
      const cancelBtn = el("button", "Durdur", "foy-btn-ghost");
      cancelBtn.type = "button";
      cancelBtn.disabled = busyReq;
      cancelBtn.onclick = async () => {
        const res = await postJson("/api/auto/cancel", {});
        msg.textContent = res.message || "";
        await pollAuto();
      };
      box.append(cancelBtn);
      return;
    }

    if (state === "awaiting_voice") {
      const approveBtn = el("button", auto.stale ? "Provayı yenile" : "Sesi üret ve bitir", "foy-btn");
      approveBtn.type = "button";
      approveBtn.disabled = busyReq || (!auto.stale && quotaShort);
      if (quotaShort && !auto.stale) {
        msg.textContent = `ElevenLabs kredisi yetmiyor: kalan ${fmtNum(quotaData.remaining)}, gereken ${fmtNum(chars)} karakter.`;
        msg.className = "foy-msg is-err";
      } else if (auto.stale) {
        msg.textContent = "Metin stüdyoda değişmiş; ses öncesi prova yenilenmeli.";
      } else if (quotaData?.state === "unknown") {
        msg.textContent = "Kalan ElevenLabs kredisi okunamadı; istersen yine de devam edebilirsin.";
      }
      approveBtn.onclick = async () => {
        const res = await postJson("/api/auto/approve-voice", {});
        if (!res.ok) {
          msg.textContent = res.message || "Onaylanamadı.";
          msg.className = "foy-msg is-err";
        }
        await pollAuto();
      };

      const editLink = el("a", "Metni düzenle", "foy-lnk");
      editLink.href = "#studio";

      const cancelBtn = el("button", "Durdur", "foy-btn-text");
      cancelBtn.type = "button";
      cancelBtn.onclick = async () => {
        const res = await postJson("/api/auto/cancel", {});
        msg.textContent = res.message || "";
        await pollAuto();
      };

      box.append(approveBtn, editLink, cancelBtn);
      return;
    }

    if (state === "blocked" || state === "error" || state === "cancelled") {
      const retryBtn = el("button", "Yeniden dene", "foy-btn");
      retryBtn.type = "button";
      retryBtn.disabled = busyReq;
      retryBtn.onclick = async () => {
        const res = await postJson("/api/auto/retry", {});
        if (!res.ok) {
          msg.textContent = res.message || "Yeniden başlatılamadı.";
          msg.className = "foy-msg is-err";
        }
        await pollAuto();
      };
      const editLink = el("a", "Metni düzenle", "foy-lnk");
      editLink.href = "#studio";
      const newBtn = el("button", "Yeni fikir", "foy-btn-text");
      newBtn.type = "button";
      newBtn.onclick = () => {
        forceIdle = true;
        renderFoy(st);
      };
      box.append(retryBtn, editLink, newBtn);
      return;
    }

    if (state !== "done") {
      shareLoadedForDoneSlug = "";
    }

    if (state === "done") {
      const slug = st?.draft?.slug || "";
      const doneKey = slug || "__done__";
      if (shareLoadedForDoneSlug !== doneKey) {
        shareLoadedForDoneSlug = doneKey;
        pollShare();
      }

      const copyBtn = el("button", "YouTube metnini kopyala", "foy-btn");
      copyBtn.type = "button";
      copyBtn.onclick = async () => {
        if (!slug) {
          msg.textContent = "Video adı (slug) bulunamadı.";
          msg.className = "foy-msg is-err";
          return;
        }
        let res;
        try {
          res = await postJson("/api/share/youtube-text", { slug });
        } catch (_) {
          msg.textContent = "Sunucuya ulaşılamadı.";
          msg.className = "foy-msg is-err";
          return;
        }
        if (!res.ok) {
          msg.textContent = res.message || "YouTube metni alınamadı.";
          msg.className = "foy-msg is-err";
          return;
        }
        try {
          await navigator.clipboard.writeText(res.text || "");
          msg.textContent = "YouTube metni panoya kopyalandı.";
          msg.className = "foy-msg is-ok";
        } catch (_) {
          msg.textContent = "Panoya erişilemedi; stüdyodan indirebilirsin.";
          msg.className = "foy-msg is-err";
        }
      };

      const shareButtons = [];
      const shareNotes = [];
      for (const [platform, btnLabel, name] of [
        ["tiktok", "TikTok'a hazırla", "TikTok"],
        ["instagram", "Instagram'a hazırla", "Instagram"],
        ["youtube", "YouTube'a hazırla", "YouTube"],
      ]) {
        const ps = shareState[platform] || { state: "idle", message: "", slug: "" };
        const isWorking = ps.state === "working";
        const sameSlug = Boolean(slug && ps.slug === slug);
        const btn = el("button", btnLabel, "foy-btn");
        btn.type = "button";
        btn.disabled = isWorking;
        btn.onclick = () => startShare(platform, slug);
        shareButtons.push(btn);

        let noteText = "";
        let noteCls = "foy-msg";
        if (isWorking && !sameSlug) {
          noteText = `${name}: başka video hazırlanıyor`;
        } else if (sameSlug && ps.state && ps.state !== "idle") {
          noteText = isWorking ? `${name} hazırlanıyor…` : ps.message || "";
          noteCls = "foy-msg" + (ps.state === "error" ? " is-err" : ps.state === "ready" ? " is-ok" : "");
        }
        if (noteText) {
          const note = el("p", noteText, noteCls);
          note.style.flexBasis = "100%";
          note.style.margin = "0";
          shareNotes.push(note);
        }
      }

      const folderBtn = el("button", "Klasörü aç", "foy-btn-ghost");
      folderBtn.type = "button";
      folderBtn.onclick = async () => {
        await postJson("/api/open-folder", {});
      };

      const newBtn = el("button", "Yeni video", "foy-btn-text");
      newBtn.type = "button";
      newBtn.onclick = () => {
        forceIdle = true;
        renderFoy(st);
      };

      const studioLink = el("a", "Stüdyo", "foy-lnk");
      studioLink.href = "#studio";

      box.append(copyBtn, ...shareButtons, folderBtn, newBtn, studioLink, ...shareNotes);
    }
  }

  function renderFoy(st) {
    const auto = st?.auto || { state: "idle", step: "", idea: "", history: [], preview_url: "", characters: 0, message: "", stale: false };
    const showIdle = forceIdle || auto.state === "idle";

    byId("foyIdle")?.classList.toggle("hidden", !showIdle);
    byId("foySheet")?.classList.toggle("hidden", showIdle);

    if (st?.ideas) renderIdeas(st.ideas);

    if (showIdle) {
      const btnStart = byId("foyStart");
      const btnIdeas = byId("foyFindIdeas");
      if (btnStart) btnStart.disabled = busyReq;
      if (btnIdeas) btnIdeas.disabled = busyReq || st?.ideas?.state === "running";
      return;
    }

    if (auto.state === "awaiting_voice" && quotaLoadedForState !== "awaiting_voice") {
      quotaLoadedForState = "awaiting_voice";
      fetchQuota();
    } else if (auto.state !== "awaiting_voice") {
      quotaLoadedForState = "";
    }

    const numLabel = videoNumberLabel(st?.draft?.slug);
    const stText = stateLabel(auto.state);
    byId("foyKick").textContent = stText ? `${numLabel} · ${stText}` : numLabel;
    byId("foyTitle").textContent = st?.draft?.title || auto.idea || "Yeni video";

    const rows = buildStepRows(auto);
    const live = st?.step && st.state !== "ready" && st.state !== "idle" ? st.step : "";
    for (const row of rows) {
      if (row.status === "now" && !row.note) row.note = live;
    }
    renderStepRows(byId("foySteps"), rows);
    renderMedia(st, auto);
    renderActions(st, auto);
  }

  function renderStepRows(list, rows) {
    list.replaceChildren();
    for (const row of rows) {
      const li = el("li", undefined, row.status === "now" ? "now" : row.status === "later" ? "later" : row.status === "err" ? "err" : "");
      if (row.status === "now") li.setAttribute("aria-current", "step");
      const sym = row.status === "done" ? "✓" : row.status === "now" ? "●" : row.status === "err" ? "✕" : "○";
      li.append(el("span", sym, "foy-d"));
      const mid = el("span", row.title);
      if (row.note) mid.append(el("small", row.note));
      li.append(mid);
      li.append(el("span", row.at || "", "foy-t foy-num"));
      list.append(li);
    }
  }

  async function pollAuto() {
    try {
      const r = await fetch("/api/status", { cache: "no-store" });
      if (!r.ok) return;
      const data = await r.json();
      lastStatus = data;
      renderFoy(data);
    } catch (_) {
      const msg = byId("foyMsg");
      if (msg && !byId("foySheet")?.classList.contains("hidden")) {
        msg.textContent = "Sunucuya ulaşılamıyor; yeniden deneniyor…";
      }
    }
  }

  byId("foyStart")?.addEventListener("click", () => startAuto(byId("foyIdea")?.value || ""));
  byId("foyFindIdeas")?.addEventListener("click", async () => {
    const status = byId("foyIdleStatus");
    if (status) status.textContent = "Gemini fikirleri hazırlıyor…";
    const res = await postJson("/api/ideas/generate", {
      topic: (byId("foyIdea")?.value || "").trim(),
      category: "all",
      style: "any",
      mode: "new",
    });
    if (!res.ok && status) status.textContent = res.message || "Fikir isteği başlatılamadı.";
    await pollAuto();
  });

  function sendFoyPreview(action) {
    byId("foyPreviewFrame")?.contentWindow?.postMessage(
      { type: "komur-preview", action },
      location.origin,
    );
  }
  byId("foyPlayPreview")?.addEventListener("click", () => sendFoyPreview("play"));
  byId("foyPausePreview")?.addEventListener("click", () => sendFoyPreview("pause"));

  const seyloriSteps = [
    ["writing", "Hikâye yazımı"],
    ["visuals", "Plan görselleri"],
    ["awaiting_voice", "Ses onayı"],
    ["rendering", "Seslendirme ve render"],
    ["done", "Teslim"],
  ];
  const seyloriStopped = ["blocked", "error", "cancelled"];
  const seyloriFormat = byId("foyFormatSeylori");
  let seyloriState = null;
  let seyloriStateKey = "";
  let seyloriPoll = null;
  let seyloriPending = false;
  let seyloriNew = false;
  let seyloriFeedback = null;
  let seyloriPollFailed = false;

  function renderSeyloriControls() {
    const state = seyloriState?.state;
    const showForm = !!state && (seyloriNew || state === "idle");
    byId("seyloriForm").classList.toggle("hidden", !showForm);
    byId("seyloriSheet").classList.toggle("hidden", !state || showForm);
    const controls = [
      ["seyloriStart", showForm],
      ["seyloriApprove", state === "awaiting_voice"],
      ["seyloriCancel", ["writing", "visuals", "awaiting_voice", "rendering"].includes(state)],
      ["seyloriRetry", seyloriStopped.includes(state)],
      ["seyloriFolder", state === "done"],
      ["seyloriShareTiktok", state === "done"],
      ["seyloriShareInstagram", state === "done"],
      ["seyloriShareYoutube", state === "done"],
      ["seyloriNew", state === "done" || seyloriStopped.includes(state)],
    ];
    for (const [id, visible] of controls) {
      const button = byId(id);
      button.classList.toggle("hidden", !visible);
      button.disabled = seyloriPending || (seyloriPollFailed && id !== "seyloriFolder");
    }
    const msg = byId("seyloriStatus");
    const connectionError = seyloriPollFailed ? "Sunucuya ulaşılamıyor. Yeniden deneniyor…" : "";
    const message = connectionError || seyloriFeedback?.message ||
      (!state ? "Durum okunuyor…" : (seyloriNew ? "" : seyloriState.message || ""));
    if (msg.textContent !== message) msg.textContent = message;
    msg.classList.toggle("is-err", !!(connectionError || seyloriFeedback?.error || (!showForm && ["blocked", "error"].includes(state))));

    renderSeyloriShare();
  }

  const seyloriShareIds = ["seyloriShareTiktok", "seyloriShareInstagram", "seyloriShareYoutube"];

  function seyloriSlug() {
    const name = String(seyloriState?.video || "").split(/[\\/]/).pop();
    return name.endsWith(".mp4") ? name.slice(0, -4) : "";
  }

  function renderSeyloriShare() {
    const note = byId("seyloriShareNote");
    if (!note) return;
    const slug = seyloriState?.state === "done" ? seyloriSlug() : "";
    const parts = [];
    let cls = "foy-msg";
    for (const id of seyloriShareIds) {
      const button = byId(id);
      const ps = shareState[button.dataset.platform] || {};
      if (ps.state === "working") button.disabled = true;
      if (!slug || ps.slug !== slug || !ps.state || ps.state === "idle") continue;
      parts.push(ps.state === "working" ? `${button.textContent.split("'")[0]} hazırlanıyor…` : ps.message || "");
      if (ps.state === "error") cls = "foy-msg is-err";
      else if (ps.state === "ready" && cls === "foy-msg") cls = "foy-msg is-ok";
    }
    const text = parts.filter(Boolean).join(" · ");
    note.textContent = text;
    note.className = cls + (text ? "" : " hidden");
  }

  function renderSeylori(st) {
    const stopped = seyloriStopped.includes(st.state);
    const current = seyloriSteps.findIndex(([key]) => key === (stopped ? st.step || "writing" : st.state));
    renderStepRows(byId("seyloriSteps"), seyloriSteps.map(([key, title], i) => {
      const hit = historyEntry(st.history, key);
      const status = st.state === "done" || i < current ? "done"
        : i > current ? "later" : stopped ? "err" : "now";
      return { status, title, note: hit?.note, at: hit?.at };
    }));

    byId("seyloriTitle").textContent = st.baslik || st.idea || "Seylori videosu";
    byId("seyloriReview").classList.toggle("hidden", st.state !== "awaiting_voice");
    if (st.state === "awaiting_voice") {
      byId("seyloriText").textContent = st.metin || "";
      byId("seyloriSource").textContent = st.kaynak ? "Kaynak · " + st.kaynak : "";
      byId("seyloriApprove").textContent = `Sesi onayla (${fmtNum(st.characters)} karakter)`;
      byId("seyloriShots").replaceChildren(...(st.gorseller || []).map((url, i) => {
        const item = el("li");
        const link = el("a");
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener";
        const img = el("img");
        img.src = url;
        img.alt = `Plan ${i + 1}`;
        link.append(img);
        item.append(link);
        return item;
      }));
    } else {
      byId("seyloriShots").replaceChildren();
    }

    const music = st.state === "done" ? st.muzik_onerileri || [] : [];
    byId("seyloriMusic").classList.toggle("hidden", !music.length);
    byId("seyloriMusicList").replaceChildren(...music.map((m) => {
      const item = el("li");
      item.append(el("strong", `${m.sanatci} · ${m.ad}`), document.createTextNode(` · ${m.not}`));
      if (m.onizleme) {
        const audio = document.createElement("audio");
        audio.controls = true;
        audio.preload = "none";
        audio.src = m.onizleme;
        audio.className = "foy-seylori-audio";
        audio.addEventListener("play", () => {
          for (const other of byId("seyloriMusicList").querySelectorAll("audio")) if (other !== audio) other.pause();
        });
        item.append(audio);
      }
      return item;
    }));

    const url = st.state === "done" ? st.video_url || videoUrlFrom(st) : "";
    const video = byId("seyloriVideo");
    byId("seyloriPlayer").classList.toggle("hidden", !url);
    if (url && video.getAttribute("src") !== url) {
      video.src = url;
    } else if (!url && video.hasAttribute("src")) {
      video.removeAttribute("src");
      video.load();
    }
  }

  function pollSeylori() {
    if (!seyloriFormat.checked || location.hash === "#studio") return;
    if (seyloriPoll) return seyloriPoll;
    seyloriPoll = (async () => {
      try {
        const r = await fetch("/api/seylori/status", { cache: "no-store" });
        if (!r.ok) throw new Error("Durum okunamadı.");
        const next = await r.json();
        const key = JSON.stringify(next);
        if (key !== seyloriStateKey) {
          if (next.state !== seyloriState?.state) {
            seyloriFeedback = null;
            seyloriNew = false;
          }
          seyloriState = next;
          seyloriStateKey = key;
          renderSeylori(next);
        }
        seyloriPollFailed = false;
      } catch (_) {
        seyloriPollFailed = true;
      } finally {
        seyloriPoll = null;
        renderSeyloriControls();
      }
    })();
    return seyloriPoll;
  }

  async function seyloriAction(path, body) {
    if (seyloriPending) return;
    seyloriPending = true;
    seyloriFeedback = null;
    renderSeyloriControls();
    try {
      const res = await postJson(path, body);
      await seyloriPoll;
      await pollSeylori();
      if (!res.ok || res.message) {
        seyloriFeedback = { error: !res.ok, message: res.message || "İstek tamamlanamadı." };
      }
      if (res.ok && path === "/api/seylori/start") {
        seyloriNew = false;
      }
    } catch (_) {
      seyloriFeedback = { error: true, message: "Sunucuya ulaşılamadı." };
    } finally {
      seyloriPending = false;
      renderSeyloriControls();
    }
  }

  function renderFormat() {
    const selected = seyloriFormat.checked;
    byId("foyKomur").classList.toggle("hidden", selected);
    byId("foySeylori").classList.toggle("hidden", !selected);
    if (selected) {
      byId("foyVideo").pause();
      sendFoyPreview("pause");
      pollSeylori();
    } else {
      byId("seyloriVideo").pause();
    }
  }

  const komurFormat = byId("foyFormatKomur");
  function selectFormat() {
    try {
      localStorage.setItem("komur-foy-format", seyloriFormat.checked ? "seylori" : "komur");
    } catch (_) {}
    renderFormat();
  }
  komurFormat.addEventListener("change", selectFormat);
  seyloriFormat.addEventListener("change", selectFormat);
  try {
    if (localStorage.getItem("komur-foy-format") === "seylori") seyloriFormat.checked = true;
  } catch (_) {}

  byId("seyloriForm").addEventListener("submit", (event) => {
    event.preventDefault();
    seyloriAction("/api/seylori/start", {
      idea: byId("seyloriIdea").value.trim(),
      hareket: byId("seyloriMotion").checked,
    });
  });
  byId("seyloriApprove").addEventListener("click", () => seyloriAction("/api/seylori/approve-voice"));
  byId("seyloriCancel").addEventListener("click", () => seyloriAction("/api/seylori/cancel"));
  byId("seyloriRetry").addEventListener("click", () => seyloriAction("/api/seylori/retry"));
  for (const id of seyloriShareIds) {
    byId(id)?.addEventListener("click", async (event) => {
      const slug = seyloriSlug();
      await startShare(event.currentTarget.dataset.platform, slug);
      renderSeyloriShare();
    });
  }
  byId("seyloriFolder").addEventListener("click", () => seyloriAction("/api/open-folder"));
  byId("seyloriNew").addEventListener("click", () => {
    seyloriNew = true;
    seyloriFeedback = null;
    byId("seyloriVideo").pause();
    byId("seyloriIdea").value = "";
    renderSeyloriControls();
    byId("seyloriIdea").focus();
  });

  window.addEventListener("hashchange", () => {
    syncRoute();
    pollSeylori();
  });
  syncRoute();
  renderFormat();
  fetchQuota();
  pollShare();
  pollAuto();
  setInterval(pollAuto, 2000);
  setInterval(pollSeylori, 2000);
})();
