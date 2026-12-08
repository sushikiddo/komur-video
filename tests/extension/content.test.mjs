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
  "globalThis.flows = { instagramFlow, tiktokFlow };",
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

  get innerText() { return [this.label, ...this.children.map((child) => child.innerText)].filter(Boolean).join(" "); }
  get textContent() { return this.innerText; }
  get isConnected() { return this.tagName === "BODY" || !!this.parentElement?.isConnected; }
  get ownerDocument() { return this.parentElement?.ownerDocument; }

  getAttribute(name) { return this.attrs[name] ?? null; }
  hasAttribute(name) { return this.getAttribute(name) !== null; }
  matches(selector) {
    if (selector === ":disabled") return this.disabled;
    return selector.split(",").some((part) => {
      const tag = part.trim().match(/^\w+/)?.[0];
      if (tag && tag.toUpperCase() !== this.tagName) return false;
      for (const [, name, op, quoted, unquoted, insensitive] of part.matchAll(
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
  return {
    body,
    ...context.flows,
    bridge: {
      async report() {},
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
