/* Kömür Paylaşım içerik betiği (TikTok, Instagram ve YouTube).
 *
 * KESİN KURAL: Tüm tıklamalar yalnızca safeClick üzerinden geçer ve
 * KomurGate.canClick izni olmadan hiçbir öğe tetiklenmez. Son Paylaş /
 * Yayınla / Kaydet / Planla tuşuna asla basılmaz; taslak doldurulur ve durulur.
 */
(() => {
  "use strict";

  const gate = globalThis.KomurGate;
  if (!gate) {
    return;
  }

  const HEARTBEAT_INTERVAL_MS = 20 * 1000;
  const FILE_TRANSFER_TIMEOUT_MS = 90 * 1000;
  const DIALOG_SELECTOR = 'dialog, [role="dialog"], [aria-modal="true"]';
  const POST_CONTAINER_SELECTOR = `${DIALOG_SELECTOR}, [role="menu"], [popover]`;
  const COVER_INPUT_SELECTOR = 'input[type="file"][accept*="image"]';
  const CAPTION_SELECTOR = 'div[contenteditable="true"]';
  const CROP_SELECTOR = 'svg[aria-label="Kırpmayı seç" i]';
  const YT_READY_COVER_SKIPPED =
    "YouTube taslağı hazır: Kömür kanalında olduğunu kontrol et, görünürlüğü seçip Kaydet'e sen bas. (kapak elle seçilmeli)";

  const seenTokens = new Set();
  let activeRun = false;

  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  function clickableTarget(el) {
    if (!el) return null;
    const ancestor =
      typeof el.closest === "function" ? el.closest(gate.CLICKABLE_ANCESTOR) : null;
    if (ancestor && typeof ancestor.click === "function") {
      return ancestor;
    }
    if (typeof el.click === "function") {
      return el;
    }
    let cur = el.parentElement;
    while (cur) {
      if (typeof cur.click === "function") {
        return cur;
      }
      cur = cur.parentElement;
    }
    return null;
  }

  function safeClick(el) {
    if (!el) {
      throw new Error("Tıklanacak öğe bulunamadı.");
    }
    if (!gate.canClick(el)) {
      throw new Error("Yasaklı paylaşım tuşuna tıklama güvenlik nedeniyle engellendi.");
    }
    const target = clickableTarget(el);
    if (!target || !gate.canClick(target)) {
      throw new Error("Yasaklı veya okunamayan tuşa tıklama güvenlik nedeniyle engellendi.");
    }
    target.click();
  }

  function isForbiddenYoutubeNode(node) {
    if (!node || typeof node !== "object") {
      return false;
    }
    const rawId =
      (typeof node.id === "string" && node.id) ||
      (typeof node.getAttribute === "function" && node.getAttribute("id")) ||
      "";
    const id = rawId.trim().toLowerCase();
    return id === "done-button" || id === "schedule-button" || id.includes("publish");
  }

  function assertYoutubeSafeTarget(el) {
    if (!el) {
      throw new Error("Tıklanacak öğe bulunamadı.");
    }
    for (const start of [el, clickableTarget(el)]) {
      for (let node = start; node; node = node.parentElement) {
        if (isForbiddenYoutubeNode(node)) {
          throw new Error(
            "YouTube yayınlama/kaydetme/planlama tuşuna tıklama güvenlik nedeniyle engellendi.",
          );
        }
      }
    }
  }

  function youtubeSafeClick(el) {
    assertYoutubeSafeTarget(el);
    safeClick(el);
  }

  function isVisible(el) {
    if (!el || typeof el.getBoundingClientRect !== "function") {
      return false;
    }
    const style = window.getComputedStyle(el);
    if (
      style.display === "none" ||
      style.visibility === "hidden" ||
      style.opacity === "0"
    ) {
      return false;
    }
    const hasOffsetParent = Boolean(el.offsetParent);
    const hasRects =
      typeof el.getClientRects === "function" && el.getClientRects().length > 0;
    if (!hasOffsetParent && !hasRects) {
      return false;
    }
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  }

  function isNodeDisabled(node) {
    if (!node) return true;
    if (node.disabled === true) return true;
    if (typeof node.hasAttribute === "function" && node.hasAttribute("disabled")) {
      return true;
    }
    if (typeof node.getAttribute === "function") {
      const ariaDisabled = node.getAttribute("aria-disabled");
      if (ariaDisabled && ariaDisabled.toLowerCase() === "true") {
        return true;
      }
    }
    return false;
  }

  function isEnabled(el) {
    if (!el || isNodeDisabled(el)) {
      return false;
    }
    const anc =
      typeof el.closest === "function" ? el.closest(gate.CLICKABLE_ANCESTOR) : null;
    if (anc && anc !== el && isNodeDisabled(anc)) {
      return false;
    }
    return true;
  }

  function findVisibleEnabled(scope, selector, eligible = () => true) {
    if (!scope || typeof scope.querySelectorAll !== "function") {
      return null;
    }
    const nodes = Array.from(scope.querySelectorAll(selector));
    for (const node of nodes) {
      if (eligible(node) && isVisible(node) && isEnabled(node)) {
        return node;
      }
    }
    return null;
  }

  function findByExactText(
    root,
    label,
    { visibleOnly = true, enabledOnly = true, selector = null, ownerSelector = null } = {},
  ) {
    if (!root || typeof root.querySelectorAll !== "function") {
      return null;
    }
    const query =
      selector ||
      "button, a, [role=button], [role=menuitem], [role=tab], span, div, p, h1, h2, h3, label";
    const nodes = Array.from(root.querySelectorAll(query));
    if (typeof root.matches === "function" && root.matches(query)) {
      nodes.unshift(root);
    }
    const matches = nodes.filter((node) => {
      if (
        ownerSelector &&
        (node.closest(ownerSelector) !== root ||
          node.querySelector(ownerSelector) ||
          clickableTarget(node)?.closest(ownerSelector) !== root)
      ) return false;
      const text = (node.innerText || node.textContent || "").trim();
      if (text !== label) return false;
      if (visibleOnly && !isVisible(node)) return false;
      if (enabledOnly && !isEnabled(node)) return false;
      return true;
    });
    if (!matches.length) {
      return null;
    }
    // En içteki (yaprak) eşleşmelerden ilk görünür olanı seç.
    for (let i = 0; i < matches.length; i += 1) {
      const candidate = matches[i];
      const hasInnerMatch = matches.some(
        (other) => other !== candidate && candidate.contains(other),
      );
      if (!hasInnerMatch) {
        return candidate;
      }
    }
    return matches[0];
  }

  function findFirstLabel(root, labels, opts) {
    for (const label of labels) {
      const el = findByExactText(root, label, opts);
      if (el) {
        return el;
      }
    }
    return null;
  }

  function newVisibleContainers(selector, existing) {
    return Array.from(document.querySelectorAll(selector)).filter(
      (node) => !existing.has(node) && isVisible(node),
    );
  }

  function isOpenDialog(dialog) {
    return dialog.isConnected && isVisible(dialog);
  }

  function findDialogLabel(dialog, labels, selector = null) {
    return isOpenDialog(dialog)
      ? findFirstLabel(dialog, labels, { selector, ownerSelector: DIALOG_SELECTOR })
      : null;
  }

  function findDialogInput(dialog, selector, eligible = () => true) {
    if (!isOpenDialog(dialog)) return null;
    // Dosya alanı gizli olabilir, ancak kendi diyaloğunda ve etkin olmalıdır.
    return Array.from(dialog.querySelectorAll(selector)).find(
      (input) =>
        input.closest(DIALOG_SELECTOR) === dialog &&
        isEnabled(input) && !input.matches(":disabled") && eligible(input),
    ) || null;
  }

  function setInputFile(input, file) {
    const dt = new DataTransfer();
    dt.items.add(file);
    input.files = dt.files;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function normalizeCaptionText(text) {
    return String(text || "")
      .replace(/[\u200B-\u200D\uFEFF]/g, "")
      .replace(/\r\n?/g, "\n")
      .replace(/\s+/g, " ")
      .trim();
  }

  function captionMatches(el, targetText) {
    const expected = normalizeCaptionText(targetText);
    if (!expected) {
      return true;
    }
    const actual = normalizeCaptionText(el.innerText || "");
    const head = expected.slice(0, 40);
    const tail = expected.slice(-20);
    return actual.includes(head) && actual.includes(tail);
  }

  function selectEditorContents(el) {
    el.focus();
    const sel = window.getSelection();
    if (sel) {
      const range = document.createRange();
      range.selectNodeContents(el);
      sel.removeAllRanges();
      sel.addRange(range);
    }
  }

  function pasteText(el, text) {
    const normalized = String(text || "").replace(/\r\n?/g, "\n");
    el.focus();
    const dt = new DataTransfer();
    dt.setData("text/plain", normalized);
    const ev = new ClipboardEvent("paste", {
      clipboardData: dt,
      bubbles: true,
      cancelable: true,
    });
    el.dispatchEvent(ev);
  }

  async function fillCaption(el, text) {
    const target = String(text || "");

    for (let attempt = 0; attempt < 2; attempt += 1) {
      selectEditorContents(el);
      await sleep(300);
      pasteText(el, target);
      await sleep(2000);
      if (captionMatches(el, target)) {
        return;
      }
    }

    // Başarısızsa metni panoya kopyalamayı dene (sessiz geç) ve hata ver.
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        await navigator.clipboard.writeText(target);
      }
    } catch (_) {
      // pano izni yoksa sessiz geç
    }
    throw new Error("Açıklama yazılamadı; elle yapıştır.");
  }

  async function dismissTips() {
    for (let i = 0; i < 3; i += 1) {
      const tip = findByExactText(document, "Anladım", { visibleOnly: true });
      if (!tip) {
        return;
      }
      safeClick(tip);
      await sleep(1000);
    }
  }

  function sendOneShot(msg) {
    return new Promise((resolve, reject) => {
      try {
        chrome.runtime.sendMessage(msg, (response) => {
          const err = chrome.runtime.lastError;
          if (err) {
            reject(new Error(err.message || "Eklenti arka planına ulaşılamadı."));
            return;
          }
          resolve(response);
        });
      } catch (err) {
        reject(err);
      }
    });
  }

  function createBridge(tok) {
    let lastWorkingMessage = "Paylaşım hazırlanıyor…";
    let nextFileId = 1;

    async function report(state, message) {
      if (state === "working" && message) {
        lastWorkingMessage = message;
      }
      try {
        return await sendOneShot({
          type: "report",
          token: tok,
          state,
          message: message || "",
        });
      } catch (_) {
        return null;
      }
    }

    async function getPayload() {
      const res = await sendOneShot({ type: "payload", token: tok });
      if (!res || !res.ok) {
        throw new Error((res && res.error) || "Paylaşım bilgileri alınamadı.");
      }
      return res.data;
    }

    function getFile(kind) {
      const id = nextFileId++;
      return new Promise((resolve, reject) => {
        let settled = false;
        const parts = [];
        let port = null;

        const finish = (err, value) => {
          if (settled) return;
          settled = true;
          clearTimeout(timer);
          if (port) {
            try {
              port.disconnect();
            } catch (_) {
              // zaten kapalı olabilir
            }
          }
          if (err) {
            reject(err);
          } else {
            resolve(value);
          }
        };

        const timer = setTimeout(() => {
          finish(new Error("Dosya aktarımı 90 saniye içinde tamamlanamadı."));
        }, FILE_TRANSFER_TIMEOUT_MS);

        try {
          port = chrome.runtime.connect({ name: "komur-share-file" });
        } catch (err) {
          finish(
            new Error(
              (err && err.message) || "Dosya aktarımı için arka plan portu açılamadı.",
            ),
          );
          return;
        }

        port.onMessage.addListener((msg) => {
          if (!msg || typeof msg !== "object" || msg.id !== id) {
            return;
          }
          if (msg.type === "file_chunk") {
            try {
              parts.push(gate.decodeBase64(msg.chunk));
            } catch (err) {
              finish(
                new Error((err && err.message) || "Dosya parçası çözümlenemedi."),
              );
            }
            return;
          }
          if (msg.type === "file_done") {
            if (!msg.ok || msg.error) {
              finish(new Error(msg.error || "Dosya alınamadı."));
            } else {
              finish(null, {
                parts,
                contentType: msg.contentType || "application/octet-stream",
              });
            }
          }
        });

        port.onDisconnect.addListener(() => {
          finish(
            new Error("Dosya aktarımı sırasında eklenti arka plan bağlantısı kesildi."),
          );
        });

        try {
          port.postMessage({ id, type: "file", token: tok, kind });
        } catch (err) {
          finish(
            new Error((err && err.message) || "Dosya isteği arka plana iletilemedi."),
          );
        }
      });
    }

    async function waitFor(selectorOrFn, timeoutMs = 30000, intervalMs = 250) {
      const queryFn =
        typeof selectorOrFn === "function"
          ? selectorOrFn
          : () => document.querySelector(selectorOrFn);
      const deadline = Date.now() + timeoutMs;
      let lastBeat = Date.now();
      while (Date.now() < deadline) {
        const found = queryFn();
        if (found) {
          return found;
        }
        if (Date.now() - lastBeat >= HEARTBEAT_INTERVAL_MS) {
          lastBeat = Date.now();
          await report("working", lastWorkingMessage);
        }
        await sleep(intervalMs);
      }
      return queryFn() || null;
    }

    return {
      report,
      getPayload,
      getFile,
      waitFor,
    };
  }

  function makeFile(parts, slug, kind, contentType) {
    if (kind === "video") {
      const blob = new Blob(parts, { type: "video/mp4" });
      return new File([blob], `${slug || "video"}.mp4`, { type: "video/mp4" });
    }
    const isJpeg = String(contentType || "").toLowerCase().includes("jpeg");
    const mime = isJpeg ? "image/jpeg" : "image/png";
    const blob = new Blob(parts, { type: mime });
    return new File([blob], `${slug || "kapak"}-kapak.${isJpeg ? "jpg" : "png"}`, {
      type: mime,
    });
  }

  async function tiktokFlow(bridge, data) {
    await bridge.report("working", "TikTok: video dosyası alınıyor…");
    const videoRaw = await bridge.getFile("video");
    const videoFile = makeFile(videoRaw.parts, data.slug, "video", videoRaw.contentType);

    await bridge.report("working", "TikTok: video yükleniyor…");
    const videoInput = await bridge.waitFor('input[type="file"][accept*="video"]', 30000);
    if (!videoInput) {
      throw new Error("TikTok video yükleme alanı bulunamadı (oturum açık mı?).");
    }
    const existingVideos = new Set(document.querySelectorAll("video"));
    const existingEditors = new Set(Array.from(document.querySelectorAll(CAPTION_SELECTOR)).filter(isVisible));
    setInputFile(videoInput, videoFile);

    const uploadStarted = await bridge.waitFor(
      () =>
        Array.from(document.querySelectorAll("video")).some(
          (video) => !existingVideos.has(video) && isVisible(video),
        ) ||
        Array.from(document.querySelectorAll(CAPTION_SELECTOR)).some(
          (editor) => !existingEditors.has(editor) && isVisible(editor) && isEnabled(editor),
        ),
      30000,
    );
    if (!uploadStarted) {
      throw new Error("Video sayfaya verilemedi");
    }

    await bridge.report("working", "TikTok: açıklama alanı bekleniyor…");
    const editor = await bridge.waitFor(
      () => findVisibleEnabled(document, CAPTION_SELECTOR),
      120000,
    );
    if (!editor) {
      throw new Error("TikTok açıklama alanı bulunamadı.");
    }
    await sleep(5000);
    await dismissTips();

    await bridge.report("working", "TikTok: açıklama yazılıyor…");
    await fillCaption(editor, data.text);
    editor.dispatchEvent(
      new KeyboardEvent("keydown", {
        key: "Escape",
        code: "Escape",
        keyCode: 27,
        bubbles: true,
      }),
    );

    await bridge.report("working", "TikTok: kapak hazırlanıyor…");
    const coverRaw = await bridge.getFile("cover");
    const coverFile = makeFile(coverRaw.parts, data.slug, "cover", coverRaw.contentType);

    // TUZAK: "Değiştir" videoyu değiştirir, "Düzenle" video düzenleyicisini açar; bunlara basma.
    const editCover = await bridge.waitFor(
      () => findByExactText(document, "Kapağı düzenle", { visibleOnly: true }),
      120000,
    );
    if (!editCover) {
      throw new Error("TikTok 'Kapağı düzenle' düğmesi bulunamadı.");
    }
    await sleep(5000);
    await dismissTips();

    const existingDialogs = new Set(document.querySelectorAll(DIALOG_SELECTOR));
    const uploadLabels = ["Kapak yükle", "Görsel yükle", "Yükle"];
    safeClick(editCover);

    const coverDialog = await bridge.waitFor(
      () => newVisibleContainers(DIALOG_SELECTOR, existingDialogs).find(
        (dialog) => findDialogInput(dialog, COVER_INPUT_SELECTOR) ||
          findDialogLabel(dialog, uploadLabels),
      ),
      15000,
    );
    if (!coverDialog) {
      throw new Error("TikTok kapak diyaloğu bulunamadı.");
    }

    const uploadTab = findDialogLabel(coverDialog, uploadLabels);
    if (uploadTab) {
      safeClick(uploadTab);
      await sleep(2000);
    }

    const imgInput = await bridge.waitFor(
      () => findDialogInput(coverDialog, COVER_INPUT_SELECTOR),
      15000,
    );
    if (!imgInput) {
      throw new Error("TikTok kapak yükleme alanı bulunamadı.");
    }

    setInputFile(imgInput, coverFile);
    await sleep(5000);

    await bridge.report("working", "TikTok: kapak kaydediliyor…");
    const saveBtn = await bridge.waitFor(
      () => findDialogLabel(coverDialog, ["Kaydet"], "button, [role=button]"),
      15000,
    );
    if (!saveBtn) {
      throw new Error("TikTok kapak penceresinde 'Kaydet' düğmesi bulunamadı.");
    }
    safeClick(saveBtn);
    await sleep(4000);
  }

  async function instagramFlow(bridge, data) {
    await sleep(3000);

    await bridge.report("working", "Instagram: Yeni Gönderi açılıyor…");
    const createIcon = await bridge.waitFor(() => {
      for (const selector of [
        'svg[aria-label="Yeni gönderi" i]',
        'svg[aria-label="Oluştur" i]',
        'svg[aria-label="Gönderi"]',
      ]) {
        const el = findVisibleEnabled(document, selector);
        if (el) return el;
      }
      return null;
    }, 20000);
    if (!createIcon) {
      throw new Error("Instagram yeni gönderi ikonu bulunamadı (oturum açık mı?).");
    }

    const existingContainers = new Set(document.querySelectorAll(POST_CONTAINER_SELECTOR));
    const findUpload = () => {
      for (const dialog of newVisibleContainers(DIALOG_SELECTOR, existingContainers)) {
        const input = findDialogInput(dialog, 'input[type="file"]', (file) => {
          const accept = (file.getAttribute("accept") || "").toLowerCase();
          const types = accept.split(",").map((type) => type.trim()).filter(Boolean);
          return !types.length || types.some((type) => !type.startsWith("image/"));
        });
        if (input) return { dialog, input };
      }
      return null;
    };
    safeClick(createIcon);

    const afterCreate = await bridge.waitFor(() => {
      const directUpload = findUpload();
      if (directUpload) return { directUpload };
      for (const scope of newVisibleContainers(POST_CONTAINER_SELECTOR, existingContainers)) {
        const item = findByExactText(scope, "Gönderi", { ownerSelector: POST_CONTAINER_SELECTOR });
        if (item) return { postMenu: item };
      }
      return null;
    }, 10000);
    if (!afterCreate) {
      throw new Error("Instagram yükleme penceresi açılamadı.");
    }
    if (afterCreate.postMenu) {
      safeClick(afterCreate.postMenu);
      await sleep(2000);
    }

    await bridge.report("working", "Instagram: video dosyası alınıyor…");
    const videoRaw = await bridge.getFile("video");
    const videoFile = makeFile(videoRaw.parts, data.slug, "video", videoRaw.contentType);

    await bridge.report("working", "Instagram: video yükleniyor…");
    const upload = await bridge.waitFor(findUpload, 15000);
    if (!upload) {
      throw new Error("Instagram video yükleme alanı bulunamadı.");
    }
    const { dialog, input: videoInput } = upload;
    setInputFile(videoInput, videoFile);

    await bridge.report("working", "Instagram: kırpma ayarlanıyor…");
    const findCrop = () => isOpenDialog(dialog)
      ? findVisibleEnabled(dialog, CROP_SELECTOR, (icon) =>
          icon.closest(DIALOG_SELECTOR) === dialog &&
          clickableTarget(icon)?.closest(DIALOG_SELECTOR) === dialog,
        )
      : null;
    const cropStep = await bridge.waitFor(() => {
      const ok = findDialogLabel(dialog, ["Tamam"]);
      if (ok) return { ok };
      const crop = findCrop();
      return crop ? { crop } : null;
    }, 30000);

    let cropIcon = cropStep?.crop;
    if (cropStep?.ok) {
      safeClick(cropStep.ok);
      cropIcon = await bridge.waitFor(findCrop, 30000);
    }
    if (!cropIcon) {
      throw new Error("Video sayfaya verilemedi");
    }

    safeClick(cropIcon);
    await sleep(1000);
    const orig = findDialogLabel(dialog, ["Orijinal"]);
    if (orig) {
      safeClick(orig);
      await sleep(1000);
    }

    const next1 = await bridge.waitFor(
      () => findDialogLabel(dialog, ["İleri"]),
      15000,
    );
    if (!next1) {
      throw new Error("Instagram 'İleri' adımı bulunamadı.");
    }
    safeClick(next1);
    await sleep(4000);

    await bridge.report("working", "Instagram: kapak yükleniyor…");
    const coverRaw = await bridge.getFile("cover");
    const coverFile = makeFile(coverRaw.parts, data.slug, "cover", coverRaw.contentType);

    const imgInput = await bridge.waitFor(
      () => findDialogInput(dialog, COVER_INPUT_SELECTOR),
      15000,
    );
    if (!imgInput) {
      throw new Error("Instagram kapak yükleme alanı bulunamadı.");
    }
    setInputFile(imgInput, coverFile);
    await sleep(5000);

    const next2 = await bridge.waitFor(
      () => findDialogLabel(dialog, ["İleri"]),
      15000,
    );
    if (!next2) {
      throw new Error("Instagram kapak sonrası 'İleri' adımı bulunamadı.");
    }
    safeClick(next2);
    await sleep(4000);

    await bridge.report("working", "Instagram: açıklama yazılıyor…");
    const box = await bridge.waitFor(
      () => isOpenDialog(dialog) && findVisibleEnabled(
        dialog,
        CAPTION_SELECTOR,
        (editor) => editor.closest(DIALOG_SELECTOR) === dialog,
      ),
      30000,
    );
    if (!box) {
      throw new Error("Instagram açıklama alanı bulunamadı.");
    }
    await fillCaption(box, data.text);
    await sleep(2000);
    // DUR: Instagram'da "Paylaş" sağ üsttedir ve asla tıklanmaz.
  }

  async function youtubeFlow(bridge, data) {
    await bridge.report("working", "YouTube: yükleme penceresi açılıyor…");
    const uploadIcon = await bridge.waitFor(
      () => findVisibleEnabled(document, "#upload-icon"),
      20000,
    );
    if (!uploadIcon) {
      throw new Error("YouTube yükleme düğmesi (#upload-icon) bulunamadı (oturum açık mı?).");
    }
    youtubeSafeClick(uploadIcon);

    const findFileInput = () => {
      const dlg = document.querySelector("ytcp-uploads-dialog");
      if (!dlg) return null;
      const inp = dlg.querySelector('input[type="file"][name="Filedata"]');
      if (!inp || !isEnabled(inp) || inp.matches(":disabled")) return null;
      return { dialog: dlg, input: inp };
    };
    const upload = await bridge.waitFor(findFileInput, 15000);
    if (!upload) {
      throw new Error("YouTube video yükleme alanı bulunamadı.");
    }

    await bridge.report("working", "YouTube: video dosyası alınıyor…");
    const videoRaw = await bridge.getFile("video");
    const videoFile = makeFile(videoRaw.parts, data.slug, "video", videoRaw.contentType);

    await bridge.report("working", "YouTube: video yükleniyor…");
    setInputFile(upload.input, videoFile);

    await bridge.report("working", "YouTube: ayrıntılar alanı bekleniyor…");
    const titleBox = await bridge.waitFor(
      () => findVisibleEnabled(document, "ytcp-uploads-dialog #title-textarea #textbox"),
      60000,
    );
    if (!titleBox) {
      throw new Error("YouTube başlık alanı bulunamadı.");
    }
    // YouTube başlığa dosya adını kendisi yazar; yerleşmesini bekle.
    await sleep(3000);

    await bridge.report("working", "YouTube: başlık yazılıyor…");
    await fillCaption(titleBox, data.title);

    const descBox = await bridge.waitFor(
      () => findVisibleEnabled(document, "ytcp-uploads-dialog #description-textarea #textbox"),
      15000,
    );
    if (!descBox) {
      throw new Error("YouTube açıklama alanı bulunamadı.");
    }
    if (data.text) {
      await bridge.report("working", "YouTube: açıklama yazılıyor…");
      await fillCaption(descBox, data.text);
    }

    let coverSkipped = false;
    const dialog = document.querySelector("ytcp-uploads-dialog") || upload.dialog;
    const coverInput = dialog
      ? Array.from(dialog.querySelectorAll('input#file-loader[accept*="image"]')).find(
          (inp) => isEnabled(inp) && !inp.matches(":disabled"),
        ) || null
      : null;

    if (coverInput) {
      await bridge.report("working", "YouTube: kapak yükleniyor…");
      const coverRaw = await bridge.getFile("cover");
      const coverFile = makeFile(coverRaw.parts, data.slug, "cover", coverRaw.contentType);
      setInputFile(coverInput, coverFile);
      await sleep(2000);
    } else {
      coverSkipped = true;
      await bridge.report("working", "YouTube: kapak bu kanalda yüklenemiyor, atlandı");
    }

    await bridge.report("working", "YouTube: çocuklara özel ayarı seçiliyor…");
    const notForKids = await bridge.waitFor(
      () =>
        findVisibleEnabled(
          document,
          'ytcp-uploads-dialog tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]',
        ) ||
        findVisibleEnabled(
          document,
          'tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]',
        ),
      15000,
    );
    if (!notForKids) {
      throw new Error("YouTube 'Hayır, çocuklara özel değil' seçeneği bulunamadı.");
    }
    if (typeof notForKids.scrollIntoView === "function") {
      notForKids.scrollIntoView({ block: "center" });
    }
    youtubeSafeClick(notForKids);
    await sleep(500);
    const isChecked =
      notForKids.getAttribute("aria-checked") === "true" ||
      notForKids.hasAttribute("checked") ||
      notForKids.checked === true;
    if (!isChecked) {
      throw new Error("YouTube 'Hayır, çocuklara özel değil' seçeneği işaretlenemedi.");
    }

    for (let step = 1; step <= 3; step += 1) {
      await bridge.report("working", `YouTube: İleri adımına geçiliyor (${step}/3)…`);
      const nextBtn = await bridge.waitFor(
        () =>
          findVisibleEnabled(document, "ytcp-uploads-dialog #next-button") ||
          findVisibleEnabled(document, "#next-button"),
        30000,
      );
      if (!nextBtn) {
        throw new Error(`YouTube 'İleri' düğmesi (${step}/3) bulunamadı veya etkinleşmedi.`);
      }
      youtubeSafeClick(nextBtn);
      await sleep(2500);
    }

    const atVisibility = await bridge.waitFor(() => {
      const badge = document.querySelector("#step-badge-3");
      if (!badge || !isVisible(badge)) return null;
      const nextStill = document.querySelector("#next-button");
      const doneBtn = document.querySelector("#done-button");
      const nextHidden = !nextStill || !isVisible(nextStill);
      const doneVisible = Boolean(doneBtn && isVisible(doneBtn));
      return nextHidden || doneVisible ? badge : null;
    }, 15000);
    if (!atVisibility) {
      throw new Error("YouTube Görünürlük adımına geçilemedi.");
    }

    // DUR: Görünürlük seçeneklerine (PRIVATE/UNLISTED/PUBLIC) ve #done-button'a ASLA dokunulmaz.
    return coverSkipped ? YT_READY_COVER_SKIPPED : "";
  }

  async function run(tok) {
    const bridge = createBridge(tok);
    try {
      await bridge.report("working", "Eklenti bağlandı, bilgiler alınıyor…");
      const data = await bridge.getPayload();
      let doneMessage = "";
      if (data.platform === "tiktok" && location.hostname.includes("tiktok.com")) {
        await tiktokFlow(bridge, data);
      } else if (
        data.platform === "instagram" &&
        location.hostname.includes("instagram.com")
      ) {
        await instagramFlow(bridge, data);
      } else if (
        data.platform === "youtube" &&
        location.hostname === "studio.youtube.com"
      ) {
        doneMessage = (await youtubeFlow(bridge, data)) || "";
      } else {
        throw new Error("Açılan sayfa seçilen platformla eşleşmiyor.");
      }
      await bridge.report("done", doneMessage);
    } catch (err) {
      const message =
        (err && err.message) || String(err) || "Beklenmeyen bir hata oluştu.";
      await bridge.report("error", message);
    }
  }

  const YT_STUDIO_HOST = "studio.youtube.com";
  const YT_TOKEN_STORAGE_KEY = "komur-share-token";
  const YT_TOKEN_TTL_MS = 120 * 1000;
  const YT_CHANNEL_WAIT_MS = 10 * 1000;
  const YT_CHANNEL_POLL_MS = 200;

  let initialLoad = true;

  function isYoutubeStudio() {
    return location.hostname === YT_STUDIO_HOST;
  }

  function saveYoutubeToken(token) {
    try {
      sessionStorage.setItem(
        YT_TOKEN_STORAGE_KEY,
        JSON.stringify({ token, at: Date.now() }),
      );
    } catch (_) {
      // sessionStorage erişimi yoksa sessiz geç.
    }
  }

  function clearYoutubeToken() {
    try {
      sessionStorage.removeItem(YT_TOKEN_STORAGE_KEY);
    } catch (_) {
      // sessionStorage erişimi yoksa sessiz geç.
    }
  }

  function consumeYoutubeToken() {
    try {
      const raw = sessionStorage.getItem(YT_TOKEN_STORAGE_KEY);
      if (!raw) {
        return null;
      }
      const parsed = JSON.parse(raw);
      const token =
        parsed && typeof parsed.token === "string"
          ? gate.readToken(`#komur=${parsed.token}`)
          : null;
      const at = parsed && typeof parsed.at === "number" ? parsed.at : NaN;
      if (token && Number.isFinite(at) && Date.now() - at <= YT_TOKEN_TTL_MS) {
        clearYoutubeToken();
        return token;
      }
      clearYoutubeToken();
      return null;
    } catch (_) {
      return null;
    }
  }

  function waitForDomReady() {
    if (document.readyState !== "loading") {
      return Promise.resolve();
    }
    return new Promise((resolve) => {
      document.addEventListener("DOMContentLoaded", () => resolve(), { once: true });
    });
  }

  async function waitForYoutubeChannelPath(timeoutMs = YT_CHANNEL_WAIT_MS) {
    if (location.pathname.startsWith("/channel/")) {
      return;
    }
    const deadline = Date.now() + timeoutMs;
    const maxPolls = Math.ceil(timeoutMs / YT_CHANNEL_POLL_MS);
    for (let i = 0; i < maxPolls && Date.now() < deadline; i += 1) {
      await sleep(YT_CHANNEL_POLL_MS);
      if (location.pathname.startsWith("/channel/")) {
        return;
      }
    }
  }

  function startFlow(token) {
    if (seenTokens.has(token)) {
      return;
    }
    if (activeRun) {
      console.warn(
        "[Kömür Paylaşım] Aktif paylaşım akışı sürerken yeni anahtar geldi, yok sayıldı.",
      );
      return;
    }

    seenTokens.add(token);
    activeRun = true;

    const launch = async () => {
      if (isYoutubeStudio()) {
        await waitForDomReady();
        await waitForYoutubeChannelPath();
        clearYoutubeToken();
      }
      await run(token);
    };

    launch().finally(() => {
      activeRun = false;
    });
  }

  function handleHash() {
    const isInitial = initialLoad;
    initialLoad = false;

    const youtubeStudio = isYoutubeStudio();
    const token = gate.readToken(location.hash);
    if (token) {
      // Anahtarı adres çubuğundan hemen temizle (history.state korunur).
      history.replaceState(history.state, "", location.pathname + location.search);
      if (youtubeStudio) {
        saveYoutubeToken(token);
      }
      startFlow(token);
      return;
    }

    if (youtubeStudio && isInitial) {
      const storedToken = consumeYoutubeToken();
      if (storedToken) {
        startFlow(storedToken);
      }
    }
  }

  window.addEventListener("hashchange", handleHash);
  handleHash();
})();
