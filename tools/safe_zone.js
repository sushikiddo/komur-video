// Güvenli alan kontrolü: önizlenen index.html'de (tarayıcıda, HyperFrames çalışma zamanı olmadan) çalıştır.
// Her sahnede yalnız o sahneyi gösterir, zaman çizelgesini sahnenin sonuna yakın bir ana sarar ve
// başlık yazısını, kartı ve o anki altyazı yazısını ölçer. Sorun yoksa [] döner.
// Sınır: soldan 60, sağdan 160 (x <= 920), üstten 150, alttan 420 (y <= 1500) piksel.
(() => {
  const Z = { left: 60, right: 920, top: 150, bottom: 1500 };
  const tl = window.__timelines.main;
  const scenes = [...document.querySelectorAll("section.scene")];
  const subs = [...document.querySelectorAll(".sub")];
  const textRect = (el) => {
    const r = document.createRange();
    r.selectNodeContents(el);
    const rs = [...r.getClientRects()].filter((x) => x.width > 0);
    if (!rs.length) return null;
    return {
      left: Math.min(...rs.map((x) => x.left)), right: Math.max(...rs.map((x) => x.right)),
      top: Math.min(...rs.map((x) => x.top)), bottom: Math.max(...rs.map((x) => x.bottom)),
    };
  };
  const out = (r) => r && (r.left < Z.left - 1 || r.right > Z.right + 1 || r.top < Z.top - 1 || r.bottom > Z.bottom + 1);
  const fmt = (r) => r && `${Math.round(r.left)},${Math.round(r.top)} → ${Math.round(r.right)},${Math.round(r.bottom)}`;
  const problems = [];
  for (const sc of scenes) {
    const st = +sc.dataset.start, dur = +sc.dataset.duration;
    const t = st + dur * 0.85;
    scenes.forEach((x) => (x.style.visibility = x === sc ? "visible" : "hidden"));
    subs.forEach((x) => {
      const a = +x.dataset.start, b = a + +x.dataset.duration;
      x.style.visibility = a <= t && t < b ? "visible" : "hidden";
    });
    tl.seek(t, false);
    const id = sc.id;
    sc.querySelectorAll(".head span").forEach((s) => {
      const r = textRect(s);
      if (out(r)) problems.push(`${id} başlık ${fmt(r)}`);
    });
    const card = sc.querySelector(".card");
    if (card) {
      const c = card.getBoundingClientRect();
      if (out(c)) problems.push(`${id} kart ${fmt(c)}`);
      card.querySelectorAll("*").forEach((el) => {
        if (el.closest(".stamp-wrap")) return; // mühür bilerek kartın dışına sarkar
        const r = el.getBoundingClientRect();
        if (r.width && (r.left < c.left - 2 || r.right > c.right + 2 || r.top < c.top - 2 || r.bottom > c.bottom + 2))
          problems.push(`${id} kart dışına taşan ${el.className || el.tagName} ${fmt(r)}`);
      });
      const stamp = card.querySelector(".stamp");
      if (stamp && out(stamp.getBoundingClientRect())) problems.push(`${id} mühür ${fmt(stamp.getBoundingClientRect())}`);
    }
    subs.filter((x) => x.style.visibility === "visible").forEach((x) => {
      const r = textRect(x.querySelector("span"));
      if (out(r)) problems.push(`${id} altyazı ${fmt(r)}`);
    });
  }
  scenes.forEach((x) => (x.style.visibility = ""));
  subs.forEach((x) => (x.style.visibility = ""));
  return [...new Set(problems)];
})();
