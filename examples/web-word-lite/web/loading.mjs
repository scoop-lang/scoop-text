// The release build records uncompressed sizes. Content-Length may describe
// gzip/br bytes or be missing altogether. Count only decoded bytes delivered.
const sizes = /*sizes*/{};
export async function loadAssets(folder, report = () => {}, files = sizes[folder], request = fetch) {
  const entries = Object.entries(files);
  const total = entries.reduce((sum, [, size]) => sum + size, 0);
  const received = new Map();
  const controller = new AbortController();
  function update(name, count) {
    if (controller.signal.aborted) return;
    received.set(name, count);
    report({ loaded:[...received.values()].reduce((a, b) => a + b, 0), total });
  }
  try {
    const blobs = await Promise.all(entries.map(async ([name, size]) => {
      const url = new URL("./" + folder + "/" + encodeURIComponent(name), import.meta.url);
      for (const cache of ["default", "no-store"]) {
        update(name, 0);
        try {
          const response = await request(url, { cache, signal:controller.signal });
          if (!response.ok) throw new Error("HTTP " + response.status);
          const chunks = [];
          let loaded = 0;
          if (response.body?.getReader) {
            const reader = response.body.getReader();
            try {
              for (;;) {
                const { done, value } = await reader.read();
                if (done) break;
                loaded += value.byteLength;
                if (loaded > size) {
                  await reader.cancel();
                  throw new Error("文件大小不符");
                }
                chunks.push(value);
                update(name, loaded);
              }
            } finally {
              reader.releaseLock();
            }
          } else {
            chunks.push(await response.blob());
          }
          const blob = new Blob(chunks, { type:name.endsWith(".wasm") ? "application/wasm" : "" });
          if (!size || blob.size !== size) throw new Error("文件大小不符");
          update(name, size);
          return [url.href, blob];
        } catch (error) {
          if (controller.signal.aborted) throw error;
          if (cache === "no-store") throw new Error("资源加载失败 " + name + " " + error.message);
        }
      }
    }));
    report({ loaded:total, total, initializing:true });
    return new Map(blobs);
  } catch (error) {
    controller.abort();
    throw error;
  }
}

export function loadingScreen(root, title = "正在下载编辑器和字体") {
  const label = root.querySelector("strong"), detail = root.querySelector("small");
  const bar = root.querySelector("progress"), retry = root.querySelector("button");
  retry.onclick = () => location.reload();
  let frame, stopped = false;
  return {
    update({ loaded, total, initializing }) {
      if (stopped) return;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const mib = bytes => (bytes / 1048576).toFixed(1);
        label.textContent = initializing ? "正在初始化编辑器…" : title;
        detail.textContent = mib(loaded) + " / " + mib(total) + " MiB";
        if (initializing) bar.removeAttribute("value");
        else {
          bar.value = loaded / total;
          detail.textContent += "  ·  " + Math.floor(100 * loaded / total) + "%";
        }
      });
    },
    fail(message) {
      stopped = true;
      cancelAnimationFrame(frame);
      label.textContent = "无法启动编辑器";
      detail.textContent = message;
      bar.hidden = true;
      retry.hidden = root.hidden = false;
    },
  };
}
