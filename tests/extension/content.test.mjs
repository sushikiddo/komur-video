import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import vm from "node:vm";

const readScript = (name) => fs.readFileSync(
  new URL(`../../tools/komur-chrome-extension/${name}.js`, import.meta.url), "utf8",
);
const gateSource = readScript("gate");
const flowSource = readScript("content").replace(
  'window.addEventListener("hashchange", handleHash);\n  handleHash();',
  "globalThis.flows = { instagramFlow, tiktokFlow, youtubeFlow, youtubeSafeClick };",
);

class Element {
  nodeType = 1;
  children = [];
  parentElement = null;
  hidden = false;
  disabled = false;
  clicks = 0;
  onClick = () => {};
  onChange = () => {};

  constructor(tag, attrs = {}, label = "") {
    this.tagName = tag.toUpperCase();
    this.attrs = attrs;
    this.label = label;
  }

  get id() { return this.attrs.id ?? ""; }
  get innerText() { return [this.label, ...this.children.map((child) => child.innerText)].filter(Boolean).join(" "); }
  get textContent() { return this.innerText; }
  get isConnected() { return this.tagName === "BODY" || !!this.parentElement?.isConnected; }
  get ownerDocument() { return this.parentElement?.ownerDocument; }

  getAttribute(name) { return this.attrs[name] ?? null; }
  hasAttribute(name) { return this.getAttribute(name) !== null; }
  _matchesSimple(simple) {
    if (simple === ":disabled") return this.disabled;
    const withoutAttrs = simple.replace(/\[[^\]]*\]/g, "");
    const tag = withoutAttrs.match(/^[\w-]+/)?.[0];
    if (tag && tag.toUpperCase() !== this.tagName) return false;
    const idMatch = withoutAttrs.match(/#([\w-]+)/);
    if (idMatch && this.getAttribute("id") !== idMatch[1]) return false;
    for (const [, name, op, quoted, unquoted, insensitive] of simple.matchAll(
      /\[([\w-]+)(?:(\*=|=)(?:"([^"]*)"|([\w-]+))( i)?)?\]/g,
    )) {
      let actual = this.getAttribute(name);
      if (actual === null) return false;
      const expected = quoted ?? unquoted;
      if (insensitive) actual = actual.toLowerCase();
      if (op === "=" && actual !== (insensitive ? expected.toLowerCase() : expected)) return false;
      if (op === "*=" && !actual.includes(expected)) return false;
    }
    return true;
  }
  matches(selector) {
    if (selector === ":disabled") return this.disabled;
    return selector.split(",").some((rawPart) => {
      const tokens = [];
      let cur = "";
      let inBracket = false;
      for (const ch of rawPart.trim()) {
        if (ch === "[") inBracket = true;
        else if (ch === "]") inBracket = false;
        if (!inBracket && /\s/.test(ch)) {
          if (cur) {
            tokens.push(cur);
            cur = "";
          }
        } else {
          cur += ch;
        }
      }
      if (cur) tokens.push(cur);
      if (!tokens.length) return false;
      if (!this._matchesSimple(tokens[tokens.length - 1])) return false;
      let ancestor = this.parentElement;
      for (let i = tokens.length - 2; i >= 0; i -= 1) {
        while (ancestor && !ancestor._matchesSimple(tokens[i])) {
          ancestor = ancestor.parentElement;
        }
        if (!ancestor) return false;
        ancestor = ancestor.parentElement;
      }
      return true;
    });
  }
  closest(selector) {
    return this.matches(selector) ? this : this.parentElement?.closest(selector) ?? null;
  }
  contains(el) { return el === this || this.children.some((child) => child.contains(el)); }
  querySelectorAll(selector) {
    return this.children.flatMap((child) => [
      ...(child.matches(selector) ? [child] : []), ...child.querySelectorAll(selector),
    ]);
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] ?? null; }

  append(...elements) {
    for (const el of elements) {
      el.parentElement = this;
      this.children.push(el);
    }
    this.ownerDocument?.added(elements);
  }
  remove() {
    const parent = this.parentElement;
    parent.children.splice(parent.children.indexOf(this), 1);
    this.parentElement = null;
  }
  getClientRects() {
    return this.isConnected && !this.hidden && (!this.parentElement || this.parentElement.getClientRects().length)
      ? [this.getBoundingClientRect()] : [];
  }
  getBoundingClientRect() { return { width: 1, height: 1 }; }
  click() {
    this.clicks += 1;
    this.onClick();
  }
  dispatchEvent(event) {
    if (event.type === "change") this.onChange();
    if (event.type === "paste") this.label = event.clipboardData.text;
  }
  focus() {}
  scrollIntoView() {}
}

function setup() {
  const body = new Element("body");
  const observers = new Set();
  const document = {
    body,
    added: (nodes) => observers.forEach((notify) => notify([{ addedNodes: nodes }])),
    querySelectorAll: (selector) => body.querySelectorAll(selector),
    querySelector: (selector) => body.querySelector(selector),
    execCommand() {},
  };
  Object.defineProperty(body, "ownerDocument", { value: document });
  class MutationObserver {
    constructor(callback) { this.callback = callback; }
    observe() { observers.add(this.callback); }
    disconnect() { observers.delete(this.callback); }
  }
  class DataTransfer {
    files = [];
    items = { add: (file) => this.files.push(file) };
    setData(_type, value) { this.text = value; }
  }
  class ClipboardEvent extends Event {
    constructor(type, { clipboardData }) {
      super(type);
      this.clipboardData = clipboardData;
    }
  }
  const context = vm.createContext({
    document,
    window: { getComputedStyle: () => ({}), getSelection: () => null },
    MutationObserver, Event, ClipboardEvent, DataTransfer, File, Blob, KeyboardEvent: Event,
    setTimeout: (fn) => queueMicrotask(fn),
  });
  vm.runInContext(gateSource, context);
  vm.runInContext(flowSource, context);
  const reports = [];
  return {
    body,
    reports,
    ...context.flows,
    bridge: {
      async report(state, message) { reports.push({ state, message }); },
      async getFile() { return { parts: [] }; },
      async waitFor(query) {
        return typeof query === "string" ? document.querySelector(query) : query();
      },
    },
  };
}

const dialog = () => new Element("div", { role: "dialog" });
const button = (label) => new Element("button", {}, label);
const input = (accept) => new Element("input", { type: "file", accept });
const icon = (label) => new Element("svg", { "aria-label": label });
const editor = () => new Element("div", { contenteditable: "true" });
const data = { slug: "test", text: "Bir açıklama" };

function instagramStart(body, newDialog) {
  const create = icon("Yeni Gönderi");
  const menu = new Element("div", { popover: "" });
  const post = button("Gönderi");
  body.append(create);
  menu.append(post);
  create.onClick = () => body.append(menu);
  post.onClick = () => body.append(newDialog);
  return create;
}

for (const [container, attrs] of [["menu", { role: "menu" }], ["popover", { popover: "" }]]) {
  test(`Instagram rejects Gönderi in a ${container} already present before Yeni Gönderi`, async () => {
    const { body, bridge, instagramFlow } = setup();
    const existingMenu = new Element("div", attrs);
    const oldPost = button("Gönderi");
    const unrelated = dialog();
    const unrelatedInput = input("video/mp4");
    existingMenu.append(oldPost);
    unrelated.append(unrelatedInput);
    const create = icon("Yeni Gönderi");
    create.onClick = () => existingMenu.append(button("Gönderi"));
    body.append(create, existingMenu, unrelated);

    await assert.rejects(instagramFlow(bridge, data), /yükleme penceresi açılamadı/);
    assert.equal(create.clicks, 1);
    assert.equal(oldPost.clicks, 0);
    assert.equal(unrelatedInput.files, undefined);
  });
}

test("Instagram proceeds directly to file input when Yeni Gönderi opens a new dialog without an intermediate menu", async () => {
  const { body, bridge, instagramFlow } = setup();
  const create = icon("Yeni Gönderi");
  const own = dialog();
  const video = input("video/*");
  own.append(video);
  create.onClick = () => body.append(own);
  body.append(create);

  await assert.rejects(instagramFlow(bridge, data), (err) => {
    assert.doesNotMatch(err.message, /yükleme penceresi/);
    return true;
  });
  assert.equal(create.clicks, 1);
  assert.equal(video.files?.length, 1);
});

test("Instagram opens the upload dialog via exact svg[aria-label=\"Gönderi\"] inside a link", async () => {
  const { body, bridge, instagramFlow } = setup();
  const link = new Element("a", { role: "link", href: "#" });
  const create = icon("Gönderi");
  link.append(create);
  const own = dialog();
  const video = input("video/*");
  own.append(video);
  link.onClick = () => body.append(own);
  body.append(link);

  await assert.rejects(instagramFlow(bridge, data), (err) => {
    assert.doesNotMatch(err.message, /yükleme penceresi/);
    return true;
  });
  assert.equal(link.clicks, 1);
  assert.equal(video.files?.length, 1);
});

test("Instagram requires the crop icon inside the dialog that received the video", async () => {
  const { body, bridge, instagramFlow } = setup();
  const own = dialog();
  const other = dialog();
  const foreignCrop = icon("Kırpmayı seç");
  const foreignNext = button("İleri");
  const video = input("video/mp4");
  other.append(foreignCrop, foreignNext, new Element("video"));
  own.append(video, button("İleri"), new Element("video"));
  video.onChange = () => body.append(other);
  instagramStart(body, own);

  await assert.rejects(instagramFlow(bridge, data), /Video sayfaya verilemedi/);
  assert.equal(video.files.length, 1);
  assert.equal(foreignCrop.clicks, 0);
  assert.equal(foreignNext.clicks, 0);
});

test("Instagram rejects a crop icon whose click target would be outside the creation dialog", async () => {
  const { body, bridge, instagramFlow } = setup();
  const outside = new Element("div", { onclick: "" });
  const own = dialog();
  const video = input();
  const crop = icon("Kırpmayı seç");
  own.append(video);
  outside.append(own);
  instagramStart(body, outside);
  video.onChange = () => own.append(crop);

  await assert.rejects(instagramFlow(bridge, data), /Video sayfaya verilemedi/);
  assert.equal(video.files.length, 1);
  assert.equal(outside.clicks, 0);
});

test("Instagram ignores wrapper text inherited from İleri in a nested unrelated dialog", async () => {
  const { body, bridge, instagramFlow } = setup();
  const own = dialog();
  const video = input("video/mp4");
  const wrapper = new Element("div");
  const nested = dialog();
  const next = button("İleri");
  nested.append(next);
  wrapper.append(nested);
  own.append(video);
  video.onChange = () => own.append(icon("Kırpmayı seç"), wrapper);
  instagramStart(body, own);

  await assert.rejects(instagramFlow(bridge, data), /İleri/);
  assert.equal(own.clicks, 0);
  assert.equal(wrapper.clicks, 0);
  assert.equal(next.clicks, 0);
});

test("Instagram keeps all fields in the creation dialog, including the enabled hidden cover input", async () => {
  const { body, bridge, instagramFlow } = setup();
  const old = dialog();
  const oldVideoInput = input("video/mp4");
  old.append(oldVideoInput);
  body.append(old);
  const other = dialog();
  const foreignInput = input("image/png");
  const foreignEditor = editor();
  const foreignButtons = [button("Tamam"), button("Orijinal"), button("İleri")];
  other.append(...foreignButtons, icon("Kırpmayı seç"), foreignInput, foreignEditor);

  const own = dialog();
  const video = input("video/mp4");
  const imageOnly = input("image/png,image/jpeg");
  instagramStart(body, own);
  own.append(imageOnly, video);
  const ok = button("Tamam");
  const crop = icon("Kırpmayı seç");
  const original = button("Orijinal");
  const next1 = button("İleri");
  const next2 = button("İleri");
  const cover = input("image/png");
  const disabledCover = input("image/png");
  const nested = dialog();
  const nestedInput = input("image/png");
  const nestedNext = button("İleri");
  nested.append(nestedNext, nestedInput);
  cover.hidden = true;
  disabledCover.disabled = true;
  const caption = editor();
  const publish = button("Paylaş");
  video.onChange = () => {
    video.remove();
    imageOnly.remove();
    body.append(other);
    own.append(ok);
  };
  ok.onClick = () => {
    ok.remove();
    own.append(crop, original, next1);
  };
  next1.onClick = () => {
    next1.remove();
    own.append(nested, disabledCover, cover, next2);
  };
  next2.onClick = () => own.append(caption, publish);

  await instagramFlow(bridge, data);
  for (const el of [ok, crop, original, next1, next2]) assert.equal(el.clicks, 1);
  for (const el of [...foreignButtons, nestedNext, publish]) assert.equal(el.clicks, 0);
  assert.equal(oldVideoInput.files, undefined);
  assert.equal(imageOnly.files, undefined);
  assert.equal(disabledCover.files, undefined);
  assert.equal(foreignInput.files, undefined);
  assert.equal(nestedInput.files, undefined);
  assert.equal(cover.files.length, 1);
  assert.equal(caption.label, data.text);
  assert.equal(foreignEditor.label, "");
});

for (const removeInput of [false, true]) {
  test(`TikTok rejects upload without a new indicator (input removed: ${removeInput})`, async () => {
    const { body, bridge, tiktokFlow } = setup();
    const video = input("video/mp4");
    body.append(video);
    if (removeInput) video.onChange = () => video.remove();
    else body.append(new Element("video"), editor());

    await assert.rejects(tiktokFlow(bridge, data), /Video sayfaya verilemedi/);
    assert.equal(video.files.length, 1);
  });
}

test("TikTok rejects a previously mounted video that only becomes visible after upload", async () => {
  const { body, bridge, tiktokFlow } = setup();
  const videoInput = input("video/mp4");
  const oldVideo = new Element("video");
  oldVideo.hidden = true;
  videoInput.onChange = () => { oldVideo.hidden = false; };
  body.append(videoInput, oldVideo);

  await assert.rejects(tiktokFlow(bridge, data), /Video sayfaya verilemedi/);
});

function tiktokStart(body) {
  const video = input("video/mp4");
  const caption = editor();
  const editCover = button("Kapağı düzenle");
  video.onChange = () => body.append(caption, editCover);
  body.append(video);
  return editCover;
}

test("TikTok ignores old dialogs and newly inserted generic cover containers", async () => {
  const { body, bridge, tiktokFlow } = setup();
  const editCover = tiktokStart(body);
  const old = dialog();
  const generic = new Element("div");
  const oldInput = input("image/png");
  const genericInput = input("image/png");
  const save = button("Kaydet");
  old.append(oldInput, save);
  generic.append(genericInput);
  body.append(old);
  editCover.onClick = () => body.append(generic);

  await assert.rejects(tiktokFlow(bridge, data), /kapak/);
  assert.equal(editCover.clicks, 1);
  assert.equal(oldInput.files, undefined);
  assert.equal(genericInput.files, undefined);
  assert.equal(save.clicks, 0);
});

test("TikTok uses the enabled hidden cover input and Kaydet only in the new dialog", async () => {
  const { body, bridge, tiktokFlow } = setup();
  const editCover = tiktokStart(body);
  const old = dialog();
  const oldInput = input("image/png");
  const oldSave = button("Kaydet");
  old.append(oldInput, oldSave);
  body.append(old);
  const coverDialog = dialog();
  const disabled = input("image/png");
  disabled.disabled = true;
  const cover = input("image/png");
  cover.hidden = true;
  const save = button("Kaydet");
  coverDialog.append(disabled, cover, save);
  editCover.onClick = () => body.append(coverDialog);

  await tiktokFlow(bridge, data);
  assert.equal(disabled.files, undefined);
  assert.equal(oldInput.files, undefined);
  assert.equal(cover.files.length, 1);
  assert.equal(save.clicks, 1);
  assert.equal(oldSave.clicks, 0);
});

test("TikTok errors when Kaydet exists only in another dialog", async () => {
  const { body, bridge, tiktokFlow } = setup();
  const editCover = tiktokStart(body);
  const old = dialog();
  const save = button("Kaydet");
  old.append(save);
  body.append(old);
  const coverDialog = dialog();
  const cover = input("image/png");
  coverDialog.append(cover);
  editCover.onClick = () => body.append(coverDialog);

  await assert.rejects(tiktokFlow(bridge, data), /Kaydet/);
  assert.equal(cover.files.length, 1);
  assert.equal(save.clicks, 0);
});

function buildYoutubeDom(body, { includeCover = true } = {}) {
  const uploadIcon = new Element("button", { id: "upload-icon", "aria-label": "Video yükle" });
  const uploadsDialog = new Element("ytcp-uploads-dialog");
  const fileInput = new Element("input", { type: "file", name: "Filedata", accept: "" });
  fileInput.hidden = true;
  uploadsDialog.append(fileInput);

  const titleWrap = new Element("div", { id: "title-textarea" });
  const titleBox = new Element("div", { id: "textbox", contenteditable: "true" }, "29-deneme.mp4");
  titleWrap.append(titleBox);

  const descWrap = new Element("div", { id: "description-textarea" });
  const descBox = new Element("div", { id: "textbox", contenteditable: "true" });
  descWrap.append(descBox);

  const coverInput = includeCover
    ? new Element("input", { id: "file-loader", type: "file", accept: "image/jpeg,image/png" })
    : null;
  if (coverInput) coverInput.hidden = true;

  const notForKids = new Element(
    "tp-yt-paper-radio-button",
    { name: "VIDEO_MADE_FOR_KIDS_NOT_MFK", "aria-checked": "false" },
    "Hayır, çocuklara özel değil",
  );
  notForKids.onClick = () => {
    notForKids.attrs["aria-checked"] = "true";
  };

  const nextBtn = new Element("button", { id: "next-button" }, "İleri");
  const stepBadge3 = new Element("div", { id: "step-badge-3" }, "Görünürlük");
  stepBadge3.hidden = true;
  const doneBtn = new Element("button", { id: "done-button" }, "Kaydet");
  doneBtn.hidden = true;
  const privateRadio = new Element(
    "tp-yt-paper-radio-button",
    { name: "PRIVATE" },
    "Gizli",
  );
  privateRadio.hidden = true;

  uploadIcon.onClick = () => body.append(uploadsDialog);
  fileInput.onChange = () => {
    uploadsDialog.append(titleWrap, descWrap, notForKids, nextBtn, stepBadge3, doneBtn, privateRadio);
    if (coverInput) uploadsDialog.append(coverInput);
  };
  nextBtn.onClick = () => {
    if (nextBtn.clicks === 3) {
      nextBtn.hidden = true;
      stepBadge3.hidden = false;
      doneBtn.hidden = false;
      privateRadio.hidden = false;
    }
  };

  body.append(uploadIcon);
  return {
    uploadIcon,
    uploadsDialog,
    fileInput,
    titleBox,
    descBox,
    coverInput,
    notForKids,
    nextBtn,
    stepBadge3,
    doneBtn,
    privateRadio,
  };
}

test("YouTube full flow fills details, cover, radio, clicks Next 3x and stops before #done-button", async () => {
  const { body, bridge, youtubeFlow } = setup();
  const dom = buildYoutubeDom(body, { includeCover: true });
  const ytData = {
    slug: "29-deneme",
    title: "Kömür Yeni Başlık",
    text: "Açıklama metni #shorts",
  };

  const doneMsg = await youtubeFlow(bridge, ytData);

  assert.equal(doneMsg, "");
  assert.equal(dom.uploadIcon.clicks, 1);
  assert.equal(dom.fileInput.files.length, 1);
  assert.equal(dom.titleBox.label, ytData.title);
  assert.equal(dom.descBox.label, ytData.text);
  assert.equal(dom.coverInput.files.length, 1);
  assert.equal(dom.notForKids.clicks, 1);
  assert.equal(dom.notForKids.getAttribute("aria-checked"), "true");
  assert.equal(dom.nextBtn.clicks, 3);
  assert.equal(dom.doneBtn.clicks, 0);
  assert.equal(dom.privateRadio.clicks, 0);
});

test("YouTube guard blocks #done-button, #schedule-button and any publish id on self or ancestor", () => {
  const { body, youtubeSafeClick } = setup();

  const doneBtn = new Element("button", { id: "done-button" }, "Kaydet");
  const innerSafe = new Element("span", {}, "İleri");
  doneBtn.append(innerSafe);

  const scheduleBtn = new Element("button", { id: "schedule-button" }, "Planla");
  const publishBtn = new Element("button", { id: "video-publish-btn" }, "İleri");
  const publishWrap = new Element("div", { id: "publish-container" });
  const childBtn = new Element("button", {}, "İleri");
  publishWrap.append(childBtn);

  body.append(doneBtn, scheduleBtn, publishBtn, publishWrap);

  for (const target of [doneBtn, innerSafe, scheduleBtn, publishBtn, childBtn]) {
    assert.throws(() => youtubeSafeClick(target), /güvenlik nedeniyle engellendi/);
  }
  assert.equal(doneBtn.clicks, 0);
  assert.equal(scheduleBtn.clicks, 0);
  assert.equal(publishBtn.clicks, 0);
  assert.equal(childBtn.clicks, 0);
});

test("YouTube flow continues and appends cover note when cover input is absent", async () => {
  const { body, bridge, reports, youtubeFlow } = setup();
  const dom = buildYoutubeDom(body, { includeCover: false });
  const ytData = {
    slug: "29-kapaksiz",
    title: "Kapaksız Başlık",
    text: "Açıklama",
  };

  const doneMsg = await youtubeFlow(bridge, ytData);

  assert.match(doneMsg, /\(kapak elle seçilmeli\)/);
  assert.ok(
    reports.some(
      (r) => r.state === "working" && r.message === "YouTube: kapak bu kanalda yüklenemiyor, atlandı",
    ),
  );
  assert.equal(dom.nextBtn.clicks, 3);
  assert.equal(dom.doneBtn.clicks, 0);
  assert.equal(dom.privateRadio.clicks, 0);
});

const contentSource = readScript("content");

function setupYoutubeBoot({
  hostname = "studio.youtube.com",
  pathname = "/",
  search = "",
  hash = "",
  readyState = "loading",
  initialStorage = {},
} = {}) {
  const storage = new Map(Object.entries(initialStorage));
  const sessionStorage = {
    getItem: (key) => (storage.has(key) ? storage.get(key) : null),
    setItem: (key, val) => storage.set(key, String(val)),
    removeItem: (key) => storage.delete(key),
  };
  const location = { hostname, pathname, search, hash };
  const replaceCalls = [];
  const history = {
    state: { from: "studio" },
    replaceState(state, title, url) {
      replaceCalls.push({ state, title, url });
      location.hash = "";
    },
  };
  const docListeners = new Map();
  const document = {
    readyState,
    addEventListener(type, fn) {
      if (!docListeners.has(type)) docListeners.set(type, []);
      docListeners.get(type).push(fn);
    },
  };
  const windowListeners = new Map();
  const window = {
    addEventListener(type, fn) {
      if (!windowListeners.has(type)) windowListeners.set(type, []);
      windowListeners.get(type).push(fn);
    },
  };
  const messages = [];
  const chrome = {
    runtime: {
      lastError: null,
      sendMessage(msg, cb) {
        messages.push(msg);
        cb({ ok: false, error: "stub" });
      },
    },
  };
  const context = vm.createContext({
    document,
    window,
    location,
    history,
    sessionStorage,
    chrome,
    console,
    setTimeout: (fn) => queueMicrotask(fn),
  });
  vm.runInContext(gateSource, context);
  vm.runInContext(contentSource, context);
  return {
    location,
    storage,
    replaceCalls,
    messages,
    fireDomReady() {
      document.readyState = "interactive";
      for (const fn of docListeners.get("DOMContentLoaded") || []) fn();
    },
  };
}

async function flushMicrotasks(rounds = 8) {
  for (let i = 0; i < rounds; i += 1) {
    await new Promise((resolve) => queueMicrotask(resolve));
  }
}

test("YouTube Studio document_start clears hash immediately and persists token to sessionStorage", async () => {
  const fixtureHash = "AbCdEfGhIjKlMnOpQrStUvWx";
  const env = setupYoutubeBoot({
    pathname: "/",
    search: "?foo=1",
    hash: `#komur=${fixtureHash}`,
    readyState: "loading",
  });

  assert.equal(env.location.hash, "");
  assert.equal(env.replaceCalls.length, 1);
  assert.equal(env.replaceCalls[0].url, "/?foo=1");

  const storedRaw = env.storage.get("komur-share-token");
  assert.ok(storedRaw, "token must be persisted to sessionStorage at document_start");
  const stored = JSON.parse(storedRaw);
  assert.equal(stored.token, fixtureHash);
  assert.equal(typeof stored.at, "number");
  assert.equal(env.messages.length, 0, "flow must wait for DOMContentLoaded");

  env.location.pathname = "/channel/UC12345";
  env.fireDomReady();
  await flushMicrotasks();

  assert.equal(env.storage.has("komur-share-token"), false, "sessionStorage entry must be cleared when flow starts");
  assert.ok(env.messages.some((m) => m.type === "report" && m.token === fixtureHash && m.state === "working"));
});

test("YouTube Studio without hash consumes fresh (<120s) sessionStorage token once and deletes it", async () => {
  const fixtureHash = "ZyXwVuTsRqPoNmLkJiHgFeDc";
  const env = setupYoutubeBoot({
    pathname: "/channel/UC99999",
    hash: "",
    readyState: "interactive",
    initialStorage: {
      "komur-share-token": JSON.stringify({ token: fixtureHash, at: Date.now() - 30 * 1000 }),
    },
  });

  assert.equal(env.storage.has("komur-share-token"), false, "fresh token must be removed immediately (single-use)");
  await flushMicrotasks();

  assert.ok(env.messages.some((m) => m.type === "report" && m.token === fixtureHash && m.state === "working"));
});

test("YouTube Studio without hash ignores expired (>120s) sessionStorage token", async () => {
  const fixtureHash = "ExpiredToken123456789012";
  const env = setupYoutubeBoot({
    pathname: "/channel/UC99999",
    hash: "",
    readyState: "interactive",
    initialStorage: {
      "komur-share-token": JSON.stringify({ token: fixtureHash, at: Date.now() - 121 * 1000 }),
    },
  });

  await flushMicrotasks();
  assert.equal(env.messages.length, 0, "expired token must not start flow");
});
