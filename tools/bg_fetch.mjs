// HeyGen ücretsiz ikon kataloğundan arka plan ikonları arar ve indirir (HyperFrames skill kütüphanesi üzerinden).
// Kullanım: node tools/bg_fetch.mjs --query <q> --out-dir <dir> [--count 4] [--prefix <ad>]
// Başarıda tek satır JSON: {"files": [yol, ...]}. Hata: kısa mesaj + çıkış kodu 1.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";

function fail(msg) {
  console.error(`bg_fetch: ${msg}`);
  process.exit(1);
}

const args = {};
for (let i = 2; i < process.argv.length; i += 2) args[process.argv[i].replace(/^--/, "")] = process.argv[i + 1];
if (!args.query || !args["out-dir"]) fail("--query ve --out-dir gerekli");
const count = Number(args.count || 4);
const prefix = args.prefix || "icon";

try {
  const lib = process.env.KOMUR_HEYGEN_LIB
    || path.join(os.homedir(), ".claude", "skills", "media-use", "audio", "scripts", "lib", "heygen.mjs");
  const { heygenAuthHeaders, heygenJSON, downloadTo } = await import(pathToFileURL(lib).href);
  const headers = await heygenAuthHeaders();
  const payload = await heygenJSON(
    `/assets/search?query=${encodeURIComponent(args.query)}&type=icon&limit=${count}`, { headers });
  const items = (payload.data || []).filter((r) => r && r.url).slice(0, count);
  if (!items.length) fail("uygun ikon bulunamadı");
  fs.mkdirSync(args["out-dir"], { recursive: true });
  const files = [];
  for (const [i, r] of items.entries()) {
    const file = path.join(args["out-dir"], `${prefix}-${i}.png`);
    if (!fs.existsSync(file)) {  // önce geçici dosyaya: yarım indirme önbellek sanılmasın
      await downloadTo(r.url, `${file}.part`);
      fs.renameSync(`${file}.part`, file);
    }
    files.push(file);
  }
  console.log(JSON.stringify({ files }));
} catch (e) {
  fail(String(e && e.message || e));
}
