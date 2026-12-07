import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import vm from "node:vm";

const source = fs.readFileSync(new URL("../../tools/komur-chrome-extension/background.js", import.meta.url), "utf8");

for (const stalledRequest of ["probe", "chunk"]) {
  for (const cancellation of ["timeout", "disconnect"]) {
    test(`file ${stalledRequest} body stays cancellable by ${cancellation}`, async () => {
      let connect;
      let disconnect;
      let request;
      let requestCount = 0;
      let bodyStarted;
      const reading = new Promise((resolve) => { bodyStarted = resolve; });
      let fileDone;
      const done = new Promise((resolve) => { fileDone = resolve; });
      const timers = new Map();
      const posted = [];

      vm.runInNewContext(source, {
        AbortController,
        chrome: {
          runtime: {
            onMessage: { addListener() {} },
            onConnect: { addListener(fn) { connect = fn; } },
          },
        },
        setTimeout(fn, delay) {
          assert.equal(delay, 60_000);
          const handle = Symbol();
          timers.set(handle, fn);
          return handle;
        },
        clearTimeout(handle) { timers.delete(handle); },
        async fetch(_url, { signal }) {
          requestCount += 1;
          const mustStall = requestCount === (stalledRequest === "probe" ? 1 : 2);
          return {
            ok: true,
            status: 206,
            headers: new Headers({ "content-range": "bytes 0-0/2" }),
            arrayBuffer() {
              if (!mustStall) return Promise.resolve(new ArrayBuffer(1));
              return new Promise((_resolve, reject) => {
                signal.addEventListener("abort", () => reject(new Error("Aborted")), { once: true });
                bodyStarted(signal);
              });
            },
          };
        },
      });

      connect({
        name: "komur-share-file",
        onDisconnect: { addListener(fn) { disconnect = fn; } },
        onMessage: { addListener(fn) { request = fn; } },
        postMessage(message) {
          posted.push(message);
          if (message.type === "file_done") fileDone(message);
        },
      });
      request({ type: "file", id: 1, token: "test", kind: "video" });
      const signal = await reading;

      if (cancellation === "timeout") {
        assert.equal(timers.size, 1);
        timers.values().next().value();
        assert.equal(signal.aborted, true);
        const result = await done;
        assert.equal(result.ok, false);
        assert.match(result.error, /60 saniye/);
      } else {
        disconnect();
        assert.equal(signal.aborted, true);
        await new Promise(setImmediate);
        assert.deepEqual(posted, []);
      }
      assert.equal(timers.size, 0);
    });
  }
}
