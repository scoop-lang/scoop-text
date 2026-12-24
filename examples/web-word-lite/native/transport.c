// The worker owns one mounted Scoop application. No Wasm pointer leaves a call.
#include <emscripten.h>
#include <stdint.h>

typedef int (*Dispatch)(void *, int);
typedef int (*Retire)(void *);

EM_JS(void, bind_word, (Dispatch call, void *ctx, Retire release, void *owner), {
    const events = Module["scoopWindow"];
    const port = globalThis["wordLitePort"];
    port.dispatch = kind => events.deliver(() => wasmTable.get(call)(ctx, kind));
    events.detach = () => { port.dispatch = null; };
    events.retire = () => wasmTable.get(release)(owner);
});

void word_bind(Dispatch call, void *ctx, Retire release, void *owner) {
    bind_word(call, ctx, release, owner);
}

EM_JS(double, read_parameter, (int index), {
    return globalThis["wordLitePort"].input.args[index] || 0;
});

double word_parameter(int index) { return read_parameter(index); }

EM_JS(int, read_buffer, (int text, uint8_t *out, int capacity), {
    const port = globalThis["wordLitePort"];
    const data = text == 2 ? Module["scoopResources"].get("NotoSansCJKsc-Regular.otf") : (text ? port.text : port.input.data);
    if (out && capacity === data.length) HEAPU8.set(data, out);
    return data.length;
});

int word_read(int text, uint8_t *out, int capacity) { return read_buffer(text, out, capacity); }

EM_JS(void, send_bytes, (const uint8_t *bytes, int length), {
    globalThis["wordLitePort"].output.bytes = HEAPU8.slice(bytes, bytes + length);
});
void word_bytes(const uint8_t *p, int length) { send_bytes(p, length); }

EM_JS(void, send_string, (int field, const uint8_t *bytes, int length), {
    const port = globalThis["wordLitePort"];
    const keys = ["message", "selected", "error", "source"];
    port.output[keys[field]] = port.decoder.decode(HEAPU8.subarray(bytes, bytes + length));
});
void word_string(int field, const uint8_t *p, int length) { send_string(field, p, length); }

EM_JS(void, send_rect, (int caret, int page, double x, double y, double w, double h), {
    const out = globalThis["wordLitePort"].output;
    const box = { page, x, y, w, h };
    if (caret) out.caret = box;
    else out.boxes.push(box);
});
void word_rect(int caret, int page, double x, double y, double w, double h) {
    send_rect(caret, page, x, y, w, h);
}

EM_JS(void, send_state, (int generation, int count, int chars, double width, double height,
                         double size, int bold, int italic, int flags, int tracking), {
    Object.assign(globalThis["wordLitePort"].output,
        { generation, count, chars, width, height, size, bold, italic, flags, tracking });
});
void word_state(int generation, int count, int chars, double width, double height,
                double size, int bold, int italic, int flags, int tracking) {
    send_state(generation, count, chars, width, height, size, bold, italic, flags, tracking);
}
