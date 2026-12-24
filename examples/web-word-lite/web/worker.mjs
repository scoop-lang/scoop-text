import { startEngine } from "./engine.mjs";

try {
  const engine = await startEngine(progress => self.postMessage({ progress }));
  self.onmessage = ({ data: { id, expected, ...input } }) => {
    try {
      const value = engine.run(input);
      if (expected !== undefined) {
        // Replicas must stay at exactly the editor's document and selection.
        if (value.generation !== expected.generation ||
            value.position.some((v, i) => v !== expected.position[i]))
          throw new Error("排版副本与当前文档不同步");
        return;
      }
      self.postMessage({ id, value }, value.bytes ? [value.bytes.buffer] : []);
    } catch (error) {
      if (expected !== undefined) self.postMessage({ fatal: error.message });
      else self.postMessage({ id, error: error.message });
    }
  };
  self.postMessage({ ready: true });
} catch (error) {
  self.postMessage({ fatal: String(error) });
}
