/* Kömür Paylaşım arka plan çalışanı (Manifest V3 Service Worker).
 *
 * Yalnızca yerel Kömür sunucusuyla (http://127.0.0.1:8765) konuşur:
 *   - GET /api/share/payload?token=... (tek seferlik sendMessage)
 *   - POST /api/share/report (tek seferlik sendMessage)
 *   - GET /api/share/file?token=...&kind=video|cover (yalnız dosya aktarımı portu,
 *     4 MiB Range parçaları ile)
 */
"use strict";

const API_BASE = "http://127.0.0.1:8765";
const RANGE_CHUNK_BYTES = 4 * 1024 * 1024; // 4 MiB
const FETCH_TIMEOUT_MS = 60 * 1000;
const SERVER_UNREACHABLE =
  "Kömür sunucusuna ulaşılamadı (http://127.0.0.1:8765 açık mı?).";

function uint8ToBase64(bytes) {
  const step = 0x8000;
  const parts = [];
  for (let i = 0; i < bytes.length; i += step) {
    parts.push(String.fromCharCode.apply(null, bytes.subarray(i, i + step)));
  }
  return btoa(parts.join(""));
}

async function fetchWithTimeout(
  url,
  options = {},
  { outerSignal, readResponse = (res) => res } = {},
) {
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, FETCH_TIMEOUT_MS);

  const onOuterAbort = () => controller.abort();
  if (outerSignal) {
    if (outerSignal.aborted) {
      clearTimeout(timer);
      throw new Error("Dosya aktarımı bağlantı kesildiği için durdu.");
    }
    outerSignal.addEventListener("abort", onOuterAbort, { once: true });
  }

  let res;
  try {
    res = await fetch(url, { ...options, signal: controller.signal });
    return await readResponse(res);
  } catch (err) {
    if (timedOut) {
      throw new Error("Kömür sunucusu 60 saniye içinde yanıt vermedi.");
    }
    if (outerSignal && outerSignal.aborted) {
      throw new Error("Dosya aktarımı bağlantı kesildiği için durdu.");
    }
    if (res) throw err;
    throw new Error(SERVER_UNREACHABLE);
  } finally {
    clearTimeout(timer);
    if (outerSignal) {
      outerSignal.removeEventListener("abort", onOuterAbort);
    }
  }
}

function fetchRange(url, range, signal) {
  return fetchWithTimeout(
    url,
    { cache: "no-store", headers: { Range: range } },
    {
      outerSignal: signal,
      readResponse: async (res) => ({
        res,
        buffer: res.status === 206 ? await res.arrayBuffer() : null,
      }),
    },
  );
}

async function readErrorMessage(res, fallback) {
  try {
    const data = await res.json();
    if (data && data.message) {
      return String(data.message);
    }
  } catch (_) {
    // JSON değilse varsayılan Türkçe hata kalır.
  }
  return fallback;
}

async function fetchPayload(token) {
  let res;
  try {
    res = await fetchWithTimeout(
      `${API_BASE}/api/share/payload?token=${encodeURIComponent(token)}`,
      { cache: "no-store" },
    );
  } catch (err) {
    return { ok: false, error: (err && err.message) || SERVER_UNREACHABLE };
  }
  let data = null;
  try {
    data = await res.json();
  } catch (_) {
    data = null;
  }
  if (!res.ok || !data || !data.ok) {
    return {
      ok: false,
      error: (data && data.message) || "Paylaşım oturumu geçersiz veya süresi dolmuş.",
    };
  }
  return { ok: true, data };
}

async function sendReport(token, state, message) {
  let res;
  try {
    res = await fetchWithTimeout(`${API_BASE}/api/share/report`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        token: String(token || ""),
        state: String(state || ""),
        message: String(message || ""),
      }),
    });
  } catch (err) {
    return { ok: false, error: (err && err.message) || SERVER_UNREACHABLE };
  }
  if (!res.ok) {
    return { ok: false, error: `Durum bildirilemedi (${res.status}).` };
  }
  return { ok: true };
}

async function streamFile(post, id, token, kind, signal) {
  if (kind !== "video" && kind !== "cover") {
    post({ id, type: "file_done", ok: false, error: "Geçersiz dosya türü." });
    return;
  }

  const url = `${API_BASE}/api/share/file?token=${encodeURIComponent(token)}&kind=${encodeURIComponent(kind)}`;

  try {
    // Önce Range: bytes=0-0 ile toplam dosya boyutunu ve türünü öğren.
    const { res: probeRes } = await fetchRange(url, "bytes=0-0", signal);

    if (probeRes.status === 416) {
      post({ id, type: "file_done", ok: false, error: "Sunucudaki dosya boş." });
      return;
    }
    if (!probeRes.ok && probeRes.status !== 206) {
      const errMsg = await readErrorMessage(probeRes, "Dosya sunucudan alınamadı.");
      post({ id, type: "file_done", ok: false, error: errMsg });
      return;
    }

    const contentType =
      probeRes.headers.get("content-type") || "application/octet-stream";
    const contentRange = probeRes.headers.get("content-range") || "";
    const match = contentRange.match(/^bytes\s+(\d+)-(\d+)\/(\d+)$/i);

    if (probeRes.status !== 206 || !match) {
      post({
        id,
        type: "file_done",
        ok: false,
        error: "Sunucu parça (Range) yanıtı vermedi.",
      });
      return;
    }

    const totalSize = Number(match[3]);
    if (!Number.isSafeInteger(totalSize) || totalSize <= 0) {
      post({ id, type: "file_done", ok: false, error: "Sunucudaki dosya boş veya okunamadı." });
      return;
    }

    for (let offset = 0; offset < totalSize; offset += RANGE_CHUNK_BYTES) {
      if (signal.aborted) {
        return;
      }
      const end = Math.min(offset + RANGE_CHUNK_BYTES - 1, totalSize - 1);
      const expectedLen = end - offset + 1;

      const { res: partRes, buffer } = await fetchRange(url, `bytes=${offset}-${end}`, signal);

      if (partRes.status !== 206) {
        const errMsg = await readErrorMessage(
          partRes,
          "Dosya parçası sunucudan alınamadı.",
        );
        post({ id, type: "file_done", ok: false, error: errMsg });
        return;
      }

      const bytes = new Uint8Array(buffer);
      if (bytes.length !== expectedLen) {
        post({
          id,
          type: "file_done",
          ok: false,
          error: "Dosya parçası eksik geldi.",
        });
        return;
      }

      if (!post({ id, type: "file_chunk", chunk: uint8ToBase64(bytes) })) {
        return;
      }
    }

    post({ id, type: "file_done", ok: true, contentType });
  } catch (err) {
    post({
      id,
      type: "file_done",
      ok: false,
      error: (err && err.message) || "Dosya aktarımı sırasında hata oluştu.",
    });
  }
}

// Payload ve rapor istekleri tek seferlik mesajla gelir (MV3 çalışanını uyandırır).
chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || typeof msg !== "object") {
    return false;
  }

  if (msg.type === "payload") {
    fetchPayload(msg.token)
      .then((result) => sendResponse(result))
      .catch((err) =>
        sendResponse({
          ok: false,
          error: (err && err.message) || "Paylaşım bilgileri alınamadı.",
        }),
      );
    return true;
  }

  if (msg.type === "report") {
    sendReport(msg.token, msg.state, msg.message)
      .then((result) => sendResponse(result))
      .catch((err) =>
        sendResponse({
          ok: false,
          error: (err && err.message) || "Durum bildirilemedi.",
        }),
      );
    return true;
  }

  return false;
});

// Uzun ömürlü port yalnızca dosya aktarımı için açılır.
chrome.runtime.onConnect.addListener((port) => {
  if (port.name !== "komur-share-file") {
    return;
  }
  const abortController = new AbortController();
  let disconnected = false;

  port.onDisconnect.addListener(() => {
    disconnected = true;
    abortController.abort();
  });

  function safePost(msg) {
    if (disconnected) return false;
    try {
      port.postMessage(msg);
      return true;
    } catch (_) {
      disconnected = true;
      abortController.abort();
      return false;
    }
  }

  port.onMessage.addListener((msg) => {
    if (!msg || typeof msg !== "object") return;
    if (msg.type === "file") {
      streamFile(safePost, msg.id, msg.token, msg.kind, abortController.signal);
    }
  });
});
