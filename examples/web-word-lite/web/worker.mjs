import { startEngine } from "./engine.mjs";

try {
  const engine = await startEngine();
  self.onmessage = ({ data: { id, ...input } }) => {
    try {
      const value = engine.run(input);
      self.postMessage({ id, value }, value.bytes ? [value.bytes.buffer] : []);
    } catch (error) {
      self.postMessage({ id, error: error.message });
    }
  };
  self.postMessage({ ready: true });
} catch (error) {
  self.postMessage({ fatal: String(error) });
}
