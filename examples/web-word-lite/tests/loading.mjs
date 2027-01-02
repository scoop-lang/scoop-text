import assert from "node:assert/strict";
import { loadAssets } from "../web/loading.mjs";

// No Content-Length, decoded data larger than the compressed transport, and
// a truncated first response. The retry must replace its old byte count.
const events = [], calls = [];
const blobs = await loadAssets("engine.web", event => events.push(event),
  { "app.wasm":4, "one.otf":2 }, async (url, { cache }) => {
    calls.push([url.pathname.split("/").pop(), cache]);
    if (url.pathname.endsWith("otf")) return new Response(new Uint8Array(2));
    return new Response(new ReadableStream({
      start(stream) {
        stream.enqueue(new Uint8Array(1));
        if (cache === "no-store") stream.enqueue(new Uint8Array(3));
        stream.close();
      },
    }), { headers:{ "Content-Length":"1", "Content-Encoding":"br" } });
  });
assert.equal(blobs.size, 2);
assert.equal([...blobs.values()][0].type, "application/wasm");
assert.deepEqual(calls, [["app.wasm","default"],["one.otf","default"],["app.wasm","no-store"]]);
assert(events.some(e => e.loaded > 0 && e.loaded < e.total));
assert(events.every(e => e.loaded <= e.total));
assert.deepEqual(events.at(-1), { loaded:6, total:6, initializing:true });
let aborted = false;
await assert.rejects(loadAssets("engine.web", undefined, { "bad.wasm":1, "slow.otf":3 },
  async (url, { signal }) => {
    if (url.pathname.endsWith("bad.wasm")) return new Response(null, { status:404 });
    return new Promise((resolve, reject) => signal.addEventListener("abort", () => {
      aborted = true;
      reject(signal.reason);
    }));
  }), /bad.wasm.*404/);
assert(aborted);
