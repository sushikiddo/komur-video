import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const EXT_DIR = path.resolve(__dirname, "../../tools/komur-chrome-extension");

test("manifest restricts host_permissions to exactly the four allowed origins", () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(EXT_DIR, "manifest.json"), "utf8"));
  assert.equal(manifest.manifest_version, 3);
  assert.equal(manifest.name, "Kömür Paylaşım");
  assert.equal(manifest.version, "1.1.1");

  const expectedHosts = [
    "https://www.tiktok.com/*",
    "https://www.instagram.com/*",
    "https://studio.youtube.com/*",
    "http://127.0.0.1:8765/*",
  ];
  assert.deepEqual([...manifest.host_permissions].sort(), [...expectedHosts].sort());
  assert.equal(manifest.host_permissions.length, 4);
  assert.ok(!manifest.permissions || manifest.permissions.length === 0);

  assert.equal(manifest.background?.service_worker, "background.js");
  assert.equal(manifest.content_scripts?.length, 2);

  const idleEntry = manifest.content_scripts.find((entry) => entry.run_at === "document_idle");
  const startEntry = manifest.content_scripts.find((entry) => entry.run_at === "document_start");
  assert.ok(idleEntry, "document_idle content_scripts entry must exist");
  assert.deepEqual(
    [...idleEntry.matches].sort(),
    ["https://www.instagram.com/*", "https://www.tiktok.com/*"],
  );
  assert.deepEqual(idleEntry.js, ["gate.js", "content.js"]);

  assert.ok(startEntry, "document_start content_scripts entry must exist");
  assert.deepEqual(startEntry.matches, ["https://studio.youtube.com/*"]);
  assert.deepEqual(startEntry.js, ["gate.js", "content.js"]);
});

test("content.js never dispatches Enter keyboard events", () => {
  const src = fs.readFileSync(path.join(EXT_DIR, "content.js"), "utf8");
  assert.doesNotMatch(src, /key\s*:\s*["']Enter["']/);
  assert.doesNotMatch(src, /code\s*:\s*["']Enter["']/);
  assert.doesNotMatch(src, /KeyboardEvent\([^)]*Enter/);
});

test("content.js never uses execCommand", () => {
  const src = fs.readFileSync(path.join(EXT_DIR, "content.js"), "utf8");
  assert.doesNotMatch(src, /execCommand/);
});

test("content.js restricts all .click( calls strictly inside safeClick and never passes allow", () => {
  const src = fs.readFileSync(path.join(EXT_DIR, "content.js"), "utf8");
  const allMatches = [...src.matchAll(/\.click\(/g)];
  assert.equal(allMatches.length, 1, "content.js must contain exactly one .click( call");

  assert.match(src, /function\s+safeClick\s*\(\s*el\s*\)/, "safeClick must accept only (el)");
  assert.doesNotMatch(
    src,
    /\bsafeClick\s*\([^)]*,/,
    "safeClick must never be called with an allowlist/second argument",
  );
  assert.doesNotMatch(
    src,
    /\bcanClick\s*\([^)]*,/,
    "canClick must never be called with a second argument",
  );

  const safeStart = src.indexOf("function safeClick(");
  assert.ok(safeStart >= 0, "safeClick function must exist");
  const bodyStart = src.indexOf("{", safeStart);
  let depth = 0;
  let safeEnd = -1;
  for (let i = bodyStart; i < src.length; i += 1) {
    if (src[i] === "{") depth += 1;
    else if (src[i] === "}") {
      depth -= 1;
      if (depth === 0) {
        safeEnd = i;
        break;
      }
    }
  }
  assert.ok(safeEnd > bodyStart, "safeClick closing brace must be found");

  const clickIdx = allMatches[0].index;
  assert.ok(
    clickIdx > bodyStart && clickIdx < safeEnd,
    "the sole .click( call must be inside safeClick",
  );
});

test("gate.js has no allow parameter on canClick or isForbidden", () => {
  const gateSrc = fs.readFileSync(path.join(EXT_DIR, "gate.js"), "utf8");
  assert.match(gateSrc, /function\s+canClick\s*\(\s*el\s*\)/);
  assert.match(gateSrc, /function\s+isForbidden\s*\(\s*texts\s*\)/);
});

test("extension scripts contain no eval or remote code execution", () => {
  for (const name of ["gate.js", "background.js", "content.js"]) {
    const src = fs.readFileSync(path.join(EXT_DIR, name), "utf8");
    assert.doesNotMatch(src, /\beval\s*\(/, `${name} must not use eval`);
    assert.doesNotMatch(src, /\bnew\s+Function\b/, `${name} must not use new Function`);
  }
});
