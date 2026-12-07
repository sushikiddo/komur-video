import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const EXT_DIR = path.resolve(__dirname, "../../tools/komur-chrome-extension");

function loadGate() {
  const code = fs.readFileSync(path.join(EXT_DIR, "gate.js"), "utf8");
  const sandbox = {};
  sandbox.globalThis = sandbox;
  vm.runInNewContext(code, sandbox, { filename: "gate.js" });
  return sandbox.KomurGate;
}

function makeDoc(nodesById = {}) {
  return {
    getElementById(id) {
      return Object.prototype.hasOwnProperty.call(nodesById, id) ? nodesById[id] : null;
    },
  };
}

function makeEl({
  tagName = "DIV",
  type = null,
  form = null,
  inForm = false,
  innerText = "",
  textContent = undefined,
  ariaLabel = null,
  title = null,
  ariaLabelledBy = null,
  onclick = null,
  ownerDocument = null,
  innerSvgAriaLabels = [],
  parentElement = null,
  clickable = false,
  throwOn = null,
} = {}) {
  const el = {
    tagName,
    get parentElement() {
      if (throwOn === "parentElement" || throwOn === "all") {
        throw new Error("parentElement okunamadı");
      }
      return parentElement;
    },
    get form() {
      if (throwOn === "form" || throwOn === "all") {
        throw new Error("form okunamadı");
      }
      return form;
    },
    get ownerDocument() {
      return ownerDocument;
    },
    get innerText() {
      if (throwOn === "innerText" || throwOn === "all") {
        throw new Error("innerText okunamadı");
      }
      return innerText;
    },
    get textContent() {
      if (throwOn === "textContent" || throwOn === "all") {
        throw new Error("textContent okunamadı");
      }
      return textContent;
    },
    getAttribute(name) {
      if (throwOn === "getAttribute" || throwOn === "all") {
        throw new Error("getAttribute okunamadı");
      }
      if (name === "aria-label") return ariaLabel;
      if (name === "title") return title;
      if (name === "aria-labelledby") return ariaLabelledBy;
      if (name === "onclick") return onclick;
      if (name === "type") return type;
      if (name === "form") return typeof form === "string" ? form : null;
      return null;
    },
    matches(selector) {
      return clickable || tagName === "BUTTON" || (onclick !== null && selector.includes("[onclick]"));
    },
    querySelectorAll(sel) {
      if (throwOn === "querySelectorAll" || throwOn === "all") {
        throw new Error("querySelectorAll okunamadı");
      }
      if (sel === "svg[aria-label]") {
        return innerSvgAriaLabels.map((lbl) => ({
          getAttribute(attr) {
            return attr === "aria-label" ? lbl : null;
          },
        }));
      }
      return [];
    },
    closest(selector) {
      if (throwOn === "closest" || throwOn === "all") {
        throw new Error("closest okunamadı");
      }
      if (selector === "form") {
        return inForm ? { tagName: "FORM" } : null;
      }
      return el.matches(selector) ? el : parentElement?.closest(selector) ?? null;
    },
  };
  return el;
}

const gate = loadGate();

test("words extracts lowercase Turkish letter sequences", () => {
  assert.deepEqual(Array.from(gate.words("PAYLAŞ! Şimdi (123)")), ["paylaş", "şimdi"]);
  assert.deepEqual(Array.from(gate.words("Yeni gönderi")), ["yeni", "gönderi"]);
  assert.deepEqual(Array.from(gate.words("")), []);
});

test("canClick blocks forbidden words on element text", () => {
  const forbidden = [
    "Paylaş",
    " paylaş ",
    "PAYLAŞ",
    "Share",
    "Share now",
    "Gönder",
    "Yayınla",
    "Publish",
    "PUBLISH",
    "Post",
    "Paylaşın",
    "Gönderin",
  ];
  for (const label of forbidden) {
    assert.equal(gate.canClick(makeEl({ innerText: label })), false, `should block ${label}`);
  }
});

test("canClick blocks forbidden words in aria-label and title", () => {
  assert.equal(gate.canClick(makeEl({ innerText: "", ariaLabel: "Paylaş" })), false);
  assert.equal(gate.canClick(makeEl({ innerText: "", ariaLabel: " Share " })), false);
  assert.equal(gate.canClick(makeEl({ innerText: "", title: "Gönder" })), false);
  assert.equal(gate.canClick(makeEl({ innerText: "", title: "Publish video" })), false);
});

test("canClick blocks forbidden words referenced by aria-labelledby", () => {
  const doc = makeDoc({
    "lbl-paylas": makeEl({ innerText: "Paylaş" }),
    "lbl-ileri": makeEl({ innerText: "İleri" }),
  });

  assert.equal(
    gate.canClick(makeEl({ innerText: "", ariaLabelledBy: "lbl-paylas", ownerDocument: doc })),
    false,
  );
  assert.equal(
    gate.canClick(
      makeEl({ innerText: "İleri", ariaLabelledBy: "lbl-paylas", ownerDocument: doc }),
    ),
    false,
  );
  assert.equal(
    gate.canClick(makeEl({ innerText: "", ariaLabelledBy: "lbl-ileri", ownerDocument: doc })),
    true,
  );

  // Tıklanabilir atadaki aria-labelledby de denetlenir.
  const anc = makeEl({
    tagName: "BUTTON",
    clickable: true,
    innerText: "",
    ariaLabelledBy: "lbl-paylas",
    ownerDocument: doc,
  });
  assert.equal(gate.canClick(makeEl({ innerText: "İkon", parentElement: anc })), false);
});

test("canClick blocks forbidden words on clickable ancestor and outer nested ancestor", () => {
  const ancText = makeEl({ clickable: true, innerText: "Paylaş" });
  assert.equal(gate.canClick(makeEl({ innerText: "", parentElement: ancText })), false);

  const ancAria = makeEl({ innerText: "", ariaLabel: "Share" });
  assert.equal(gate.canClick(makeEl({ innerText: "İkon", parentElement: ancAria })), false);

  const ancTitle = makeEl({ innerText: "", title: "Gönder" });
  assert.equal(gate.canClick(makeEl({ innerText: "", parentElement: ancTitle })), false);

  // İç içe iki tıklanabilir ata: içteki güvenli, dıştaki "Share" → reddedilir.
  const outerShare = makeEl({ tagName: "DIV", clickable: true, ariaLabel: "Share" });
  const innerSafe = makeEl({
    tagName: "BUTTON",
    clickable: true,
    innerText: "İleri",
    parentElement: outerShare,
  });
  const innerSpan = makeEl({
    tagName: "SPAN",
    innerText: "İleri",
    parentElement: innerSafe,
  });
  assert.equal(gate.canClick(innerSpan), false);
  assert.equal(gate.canClick(innerSafe), false);
});

test("canClick checks labels on roleless ancestors up to and including body", () => {
  const body = makeEl({ tagName: "BODY", ariaLabel: "Share" });
  const bodyDoc = makeDoc();
  bodyDoc.body = body;
  const titleParent = makeEl({ title: "Paylaş" });
  const distantParent = makeEl({ parentElement: body });
  const doc = makeDoc({ publish: makeEl({ innerText: "Yayınla" }) });
  const labelledParent = makeEl({ ariaLabelledBy: "publish", ownerDocument: doc });

  for (const parentElement of [titleParent, distantParent, labelledParent]) {
    assert.equal(gate.canClick(makeEl({ innerText: "İleri", parentElement, ownerDocument: bodyDoc })), false);
  }
  const safeParent = makeEl({ ariaLabel: "Düzenleyici" });
  assert.equal(gate.canClick(makeEl({ parentElement: safeParent })), false);
});

test("canClick reads roleless onclick text and ignores a nonclickable dialog's other buttons", () => {
  const handler = makeEl({ onclick: "", innerText: "İleri Paylaş" });
  assert.equal(gate.canClick(makeEl({ innerText: "İleri", parentElement: handler })), false);

  const dialog = makeEl({ innerText: "İleri Paylaş", textContent: "İleri Paylaş" });
  const next = makeEl({ tagName: "BUTTON", innerText: "İleri", parentElement: dialog });
  assert.equal(gate.canClick(next), true);
});

test("canClick rejects elements with empty labels unless own or inner svg aria-label is set", () => {
  assert.equal(gate.canClick(makeEl({ innerText: "" })), false);
  assert.equal(gate.canClick(makeEl({ innerText: "   ", ariaLabel: "  ", title: "" })), false);
  assert.equal(
    gate.canClick(makeEl({ innerText: "", parentElement: makeEl({ innerText: "  " }) })),
    false,
  );

  // İçindeki svg aria-label dolu ve güvenli ise izin verilir.
  assert.equal(
    gate.canClick(makeEl({ innerText: "", innerSvgAriaLabels: ["Kırpmayı seç"] })),
    true,
  );
  // İçindeki svg aria-label yasak sözcük içeriyorsa reddedilir.
  assert.equal(
    gate.canClick(makeEl({ innerText: "", innerSvgAriaLabels: ["Paylaş"] })),
    false,
  );
});

test("canClick rejects button[type=submit] and submit buttons inside forms", () => {
  assert.equal(
    gate.canClick(makeEl({ tagName: "BUTTON", type: "submit", innerText: "İleri" })),
    false,
  );
  assert.equal(
    gate.canClick(makeEl({ tagName: "BUTTON", inForm: true, innerText: "İleri" })),
    false,
  );
  assert.equal(
    gate.canClick(
      makeEl({ tagName: "BUTTON", type: "button", inForm: true, innerText: "İleri" }),
    ),
    true,
  );
  assert.equal(
    gate.canClick(makeEl({ tagName: "BUTTON", innerText: "İleri" })),
    true,
  );
  assert.equal(
    gate.canClick(makeEl({ tagName: "INPUT", type: "submit", ariaLabel: "İleri" })),
    false,
  );

  // Submit düğmesinin içindeki span'a tıklamak da engellenir.
  const submitBtn = makeEl({
    tagName: "BUTTON",
    type: "submit",
    clickable: true,
    innerText: "Kaydet",
  });
  assert.equal(
    gate.canClick(makeEl({ tagName: "SPAN", innerText: "Kaydet", parentElement: submitBtn })),
    false,
  );
});

test("canClick allows safe Turkish labels including İleri, Kaydet, Gönderi and Yeni gönderi", () => {
  assert.equal(gate.canClick(makeEl({ innerText: "İleri" })), true);
  assert.equal(gate.canClick(makeEl({ innerText: "Kaydet" })), true);
  assert.equal(gate.canClick(makeEl({ innerText: "Kapağı düzenle" })), true);
  assert.equal(gate.canClick(makeEl({ innerText: "Anladım" })), true);
  assert.equal(gate.canClick(makeEl({ innerText: "Gönderi" })), true);
  assert.equal(gate.canClick(makeEl({ innerText: undefined, ariaLabel: "Yeni gönderi" })), true);
});

test("canClick has no allow exemption for forbidden words", () => {
  const postMenu = makeEl({ innerText: "Post" });
  assert.equal(gate.canClick(postMenu), false);
  assert.equal(gate.canClick(postMenu, ["post"]), false);
  assert.equal(gate.canClick(makeEl({ innerText: "Paylaş" }), ["paylaş"]), false);
  assert.equal(gate.isForbidden(["Post"], ["post"]), true);
});

test("canClick fails closed when element or ancestor is unreadable", () => {
  assert.equal(gate.canClick(null), false);
  assert.equal(gate.canClick(undefined), false);
  assert.equal(gate.canClick({}), false);
  assert.equal(gate.canClick(makeEl({ throwOn: "all" })), false);
  assert.equal(gate.canClick(makeEl({ throwOn: "innerText" })), false);
  assert.equal(gate.canClick(makeEl({ throwOn: "getAttribute" })), false);
  assert.equal(gate.canClick(makeEl({ innerText: "İleri", throwOn: "parentElement" })), false);
  assert.equal(gate.canClick(makeEl({ throwOn: "querySelectorAll" })), false);
  assert.equal(
    gate.canClick(makeEl({
      innerText: "İleri",
      parentElement: makeEl({ clickable: true, throwOn: "innerText" }),
    })),
    false,
  );
});

test("readToken parses valid #komur= token and rejects malformed hashes", () => {
  const valid = "AbCdEfGhIjKlMnOpQrSt0123_-";
  assert.equal(gate.readToken(`#komur=${valid}`), valid);
  assert.equal(gate.readToken("#komur=kisa123"), null);
  assert.equal(gate.readToken("#komur=has space and long enough 123456"), null);
  assert.equal(gate.readToken("#komur=invalid$char$1234567890123"), null);
  assert.equal(gate.readToken(`#baska=${valid}`), null);
  assert.equal(gate.readToken(""), null);
  assert.equal(gate.readToken(null), null);
});

test("decodeBase64 and joinChunks decode base64 chunks into Uint8Array views", () => {
  const p1 = Buffer.from("Merhaba ", "utf8").toString("base64");
  const p2 = Buffer.from("Kömür!", "utf8").toString("base64");

  const single = gate.decodeBase64(p1);
  assert.ok(ArrayBuffer.isView(single) && single.BYTES_PER_ELEMENT === 1);
  assert.equal(Buffer.from(Array.from(single)).toString("utf8"), "Merhaba ");

  const merged = gate.joinChunks([p1, p2]);
  assert.ok(ArrayBuffer.isView(merged) && merged.BYTES_PER_ELEMENT === 1);
  assert.equal(Buffer.from(Array.from(merged)).toString("utf8"), "Merhaba Kömür!");

  // Rastgele ikili baytlar (padding 0, 1, 2 dahil)
  const raw1 = Uint8Array.from([0, 1, 2, 255, 254]);
  const raw2 = Uint8Array.from([128, 64, 32, 16]);
  const raw3 = Uint8Array.from([7]);
  const bin = gate.joinChunks([
    Buffer.from(raw1).toString("base64"),
    Buffer.from(raw2).toString("base64"),
    Buffer.from(raw3).toString("base64"),
  ]);
  assert.deepEqual(Array.from(bin), [0, 1, 2, 255, 254, 128, 64, 32, 16, 7]);

  assert.deepEqual(Array.from(gate.joinChunks([])), []);
  assert.deepEqual(Array.from(gate.decodeBase64("")), []);
});
