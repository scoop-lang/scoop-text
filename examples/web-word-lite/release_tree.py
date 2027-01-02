"""Canonical contents and public identity of an Office Lite release."""

import hashlib

ASSETS = {
    "engine.mjs",
    "editor.mjs",
    "word-forms.mjs",
    "icons.mjs",
    "worker.mjs",
    "session.mjs",
    "loading.mjs",
    "loading.css",
    "mark.svg",
    "editor.css",
    "workspace.css",
    "workspace.mjs",
    "sheet.mjs",
    "calculate.mjs",
    "slides.mjs",
    "slides.css",
    "engine.web/app.mjs",
    "engine.web/app.wasm",
    "engine.web/native.mjs",
    "engine.web/native.wasm",
    "engine.web/resources.json",
    "engine.web/NotoSansCJKsc-Regular.otf",
    "licenses/index.html",
    "licenses/notices.zip",
    "licenses/Noto-LICENSE.txt",
}


def release_id(bundle, assets=ASSETS):
    digest = hashlib.sha256()
    for name in sorted(assets):
        digest.update(name.encode() + b"\0")
        digest.update(hashlib.sha256((bundle / name).read_bytes()).digest())
    return digest.hexdigest()[:24]
