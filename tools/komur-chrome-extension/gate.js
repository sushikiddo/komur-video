/* Kömür Paylaşım güvenlik kapısı ve saf yardımcılar.
 *
 * KESİN KURAL: Hedefin ve body'ye kadar atalarının etiketleri denetlenir.
 * Metin yalnız hedeften ve tıklanabilir atalardan okunur. Yasak sözcük
 * varsa, hedef boş/okunamaz durumdaysa veya submit tetiklerse tıklanmaz.
 */
(() => {
  "use strict";

  const FORBIDDEN_WORDS = Object.freeze([
    "paylaş",
    "paylas",
    "gönder",
    "gonder",
    "yayınla",
    "yayinla",
    "post",
    "share",
    "publish",
    "paylaşın",
    "gönderin",
  ]);

  const FORBIDDEN_SET = new Set(FORBIDDEN_WORDS);
  const CLICKABLE_ANCESTOR = "button,[role=button],a,[role=menuitem],[role=tab],[onclick]";
  const WORD_RE = /\p{L}+/gu;
  const TOKEN_RE = /^[A-Za-z0-9_-]{20,}$/;

  const B64_TABLE = new Int16Array(128).fill(-1);
  const B64_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  for (let i = 0; i < B64_CHARS.length; i += 1) {
    B64_TABLE[B64_CHARS.charCodeAt(i)] = i;
  }

  function words(text) {
    if (typeof text !== "string" || !text) {
      return [];
    }
    const matches = text.toLocaleLowerCase("tr-TR").match(WORD_RE);
    return matches ? Array.from(matches) : [];
  }

  function _asciiWords(text) {
    if (typeof text !== "string" || !text) {
      return [];
    }
    const matches = text.toLowerCase().match(WORD_RE);
    return matches ? Array.from(matches) : [];
  }

  function isForbidden(texts) {
    const list = Array.isArray(texts) ? texts : [texts];
    for (const raw of list) {
      if (typeof raw !== "string" || !raw) {
        continue;
      }
      for (const word of words(raw)) {
        if (FORBIDDEN_SET.has(word)) {
          return true;
        }
      }
      for (const word of _asciiWords(raw)) {
        if (FORBIDDEN_SET.has(word)) {
          return true;
        }
      }
    }
    return false;
  }

  function _pushNonEmpty(val, target) {
    if (typeof val === "string" && val.trim()) {
      target.push(val.trim());
      return true;
    }
    return false;
  }

  function _readLabelledBy(node, readableOut, forbiddenOut) {
    if (typeof node.getAttribute !== "function") {
      return;
    }
    const rawIds = node.getAttribute("aria-labelledby");
    if (typeof rawIds !== "string" || !rawIds.trim()) {
      return;
    }
    const doc =
      node.ownerDocument ||
      (typeof globalThis.document !== "undefined" ? globalThis.document : null);
    if (!doc || typeof doc.getElementById !== "function") {
      return;
    }
    const ids = rawIds.trim().split(/\s+/);
    for (const id of ids) {
      if (!id) continue;
      const ref = doc.getElementById(id);
      if (!ref || typeof ref !== "object") continue;

      const refInner = ref.innerText;
      if (_pushNonEmpty(refInner, readableOut)) {
        forbiddenOut.push(refInner.trim());
      }

      const refTc = ref.textContent;
      if (typeof refTc === "string" && refTc.trim()) {
        forbiddenOut.push(refTc.trim());
        if (typeof refInner !== "string") {
          readableOut.push(refTc.trim());
        }
      }

      if (typeof ref.getAttribute === "function") {
        for (const attr of ["aria-label", "title"]) {
          const v = ref.getAttribute(attr);
          if (_pushNonEmpty(v, readableOut)) {
            forbiddenOut.push(v.trim());
          }
        }
      }
    }
  }

  function _readNodeLabels(node, readableOut, forbiddenOut, readText) {
    if (readText) {
      const inner = node.innerText;
      if (_pushNonEmpty(inner, readableOut)) {
        forbiddenOut.push(inner.trim());
      }

      const tc = node.textContent;
      if (typeof tc === "string" && tc.trim()) {
        forbiddenOut.push(tc.trim());
      }
    }

    if (typeof node.getAttribute === "function") {
      for (const attr of ["aria-label", "title"]) {
        const val = node.getAttribute(attr);
        if (_pushNonEmpty(val, readableOut)) {
          forbiddenOut.push(val.trim());
        }
      }
    }

    _readLabelledBy(node, readableOut, forbiddenOut);
  }

  function _readInnerSvgLabels(el, readableOut, forbiddenOut) {
    if (typeof el.querySelectorAll !== "function") {
      return;
    }
    const svgs = el.querySelectorAll("svg[aria-label]");
    if (!svgs) return;
    for (const svg of svgs) {
      if (!svg || typeof svg.getAttribute !== "function") continue;
      const val = svg.getAttribute("aria-label");
      if (_pushNonEmpty(val, readableOut)) {
        forbiddenOut.push(val.trim());
      }
    }
  }

  function _isSubmitControl(node) {
    const tag = typeof node.tagName === "string" ? node.tagName.toUpperCase() : "";
    const attrType =
      typeof node.getAttribute === "function"
        ? String(node.getAttribute("type") || "").trim().toLowerCase()
        : "";
    const propType = typeof node.type === "string" ? node.type.trim().toLowerCase() : "";

    if (
      tag === "INPUT" &&
      (attrType === "submit" ||
        propType === "submit" ||
        attrType === "image" ||
        propType === "image")
    ) {
      return true;
    }

    if (tag === "BUTTON") {
      if (attrType === "submit") {
        return true;
      }
      const inForm = Boolean(
        node.form ||
          (typeof node.getAttribute === "function" && node.getAttribute("form")) ||
          (typeof node.closest === "function" && node.closest("form")),
      );
      if (inForm && attrType !== "button" && attrType !== "reset") {
        return true;
      }
    }

    if (!tag && attrType === "submit") {
      return true;
    }

    return false;
  }

  function canClick(el) {
    if (!el || typeof el !== "object") {
      return false;
    }

    try {
      const readable = [];
      const forbiddenCheck = [];
      const body = el.ownerDocument?.body;

      for (let node = el; node; node = node.parentElement) {
        if (_isSubmitControl(node)) return false;
        const clickable = node === el || node.matches?.(CLICKABLE_ANCESTOR);
        // Rolsüz kapsayıcı etiketleri engelleyebilir, etiketsiz hedefe izin veremez.
        _readNodeLabels(node, clickable ? readable : [], forbiddenCheck, clickable);
        if (node === body) break;
      }

      // İstisna: tıklanan öğenin içindeki svg aria-label'ı dolu ise okunabilir etiket sayılır
      // (ve aynı zamanda yasak sözcüklere karşı da denetlenir).
      _readInnerSvgLabels(el, readable, forbiddenCheck);

      if (readable.length === 0) {
        return false;
      }

      return !isForbidden(forbiddenCheck);
    } catch (_) {
      return false;
    }
  }

  function readToken(hash) {
    if (typeof hash !== "string" || !hash.startsWith("#komur=")) {
      return null;
    }
    const raw = hash.slice("#komur=".length);
    return TOKEN_RE.test(raw) ? raw : null;
  }

  function decodeBase64(b64) {
    const clean = String(b64 || "").replace(/\s+/g, "");
    if (!clean) {
      return new Uint8Array(0);
    }
    if (clean.length % 4 !== 0) {
      throw new Error("Geçersiz base64 parça uzunluğu.");
    }
    let pad = 0;
    if (clean.endsWith("==")) pad = 2;
    else if (clean.endsWith("=")) pad = 1;

    const outLen = (clean.length / 4) * 3 - pad;
    const out = new Uint8Array(outLen);
    let pos = 0;

    for (let i = 0; i < clean.length; i += 4) {
      const c0 = clean.charCodeAt(i);
      const c1 = clean.charCodeAt(i + 1);
      const c2 = clean.charCodeAt(i + 2);
      const c3 = clean.charCodeAt(i + 3);

      const v0 = c0 < 128 ? B64_TABLE[c0] : -1;
      const v1 = c1 < 128 ? B64_TABLE[c1] : -1;
      const v2 = c2 === 61 ? 0 : c2 < 128 ? B64_TABLE[c2] : -1;
      const v3 = c3 === 61 ? 0 : c3 < 128 ? B64_TABLE[c3] : -1;

      if (v0 < 0 || v1 < 0 || v2 < 0 || v3 < 0) {
        throw new Error("Geçersiz base64 karakteri.");
      }

      const triple = (v0 << 18) | (v1 << 12) | (v2 << 6) | v3;
      if (pos < outLen) out[pos++] = (triple >> 16) & 0xff;
      if (pos < outLen) out[pos++] = (triple >> 8) & 0xff;
      if (pos < outLen) out[pos++] = triple & 0xff;
    }

    return out;
  }

  function joinChunks(chunks) {
    if (!Array.isArray(chunks)) {
      throw new Error("Parça listesi bekleniyor.");
    }
    const decoded = [];
    let total = 0;
    for (const chunk of chunks) {
      const bytes = decodeBase64(chunk);
      decoded.push(bytes);
      total += bytes.length;
    }
    const merged = new Uint8Array(total);
    let offset = 0;
    for (const part of decoded) {
      merged.set(part, offset);
      offset += part.length;
    }
    return merged;
  }

  globalThis.KomurGate = Object.freeze({
    FORBIDDEN_WORDS,
    CLICKABLE_ANCESTOR,
    words,
    isForbidden,
    canClick,
    readToken,
    decodeBase64,
    joinChunks,
  });
})();
