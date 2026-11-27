// HeyGen müzik kataloğundan parça arar ve indirir (HyperFrames skill kütüphanesi üzerinden).
// Kullanım: node tools/music_fetch.mjs --query <q> [--exclude id,id] [--min-duration s] --out-dir <dir>
// Başarıda tek satır JSON: {id, name, duration, path}. Hata: kısa mesaj + çıkış kodu 1.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";

function fail(msg) {
  console.error(`music_fetch: ${msg}`);
  process.exit(1);
}

const args = {};
for (let i = 2; i < process.argv.length; i += 2) args[process.argv[i].replace(/^--/, "")] = process.argv[i + 1];
if (!args.query || !args["out-dir"]) fail("--query ve --out-dir gerekli");
const exclude = new Set((args.exclude || "").split(",").filter(Boolean));
const minDur = Number(args["min-duration"] || 0);

try {
  const lib = process.env.KOMUR_HEYGEN_LIB
    || path.join(os.homedir(), ".claude", "skills", "media-use", "audio", "scripts", "lib", "heygen.mjs");
  const { heygenAuthHeaders, searchSounds } = await import(pathToFileURL(lib).href);
  const headers = await heygenAuthHeaders();
  const results = (await searchSounds(args.query, "music", headers, { limit: 10 })).filter((r) => !exclude.has(r.id));
  if (!results.length) fail("uygun parça bulunamadı");
  const byScore = (a, b) => (b.score ?? 0) - (a.score ?? 0);
  const long = results.filter((r) => r.duration >= minDur).sort(byScore);
  const pick = long[0] || [...results].sort((a, b) => b.duration - a.duration)[0];
  fs.mkdirSync(args["out-dir"], { recursive: true });
  const file = path.join(args["out-dir"], `${pick.id}.mp3`);
  if (!fs.existsSync(file)) {
    const res = await fetch(pick.audio_url);
    if (!res.ok) fail(`indirme başarısız (HTTP ${res.status})`);
    fs.writeFileSync(file, Buffer.from(await res.arrayBuffer()));
  }
  console.log(JSON.stringify({ id: pick.id, name: pick.name, duration: pick.duration, path: file }));
} catch (e) {
  fail(String(e && e.message || e));
}
