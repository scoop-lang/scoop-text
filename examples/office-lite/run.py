"""用本地 Office Lite 网页包启动独立桌面窗口。"""

import argparse
import contextlib
import http.server
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import webbrowser


WEB = Path(__file__).resolve().parents[1] / "web-word-lite"
sys.path.insert(0, str(WEB))
from publish import TYPES, validate  # noqa: E402

HOST = "127.0.0.1"
MAX_BYTES = 128 * 1024 * 1024
CSP = (
    "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; "
    "worker-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; "
    "base-uri 'none'; form-action 'none'"
)


def snapshot(path):
    """Copy only the file chosen on the command line, without exposing its path."""
    if not path.is_file():
        raise ValueError("--open 需要一个普通文件")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"--open 文件不能超过 {MAX_BYTES // (1024 * 1024)} MiB")
    return urllib.parse.quote(path.name, safe=""), data


def handler(prefix, files, document):
    class Local(http.server.BaseHTTPRequestHandler):
        def log_message(self, _format, *args):
            # Never write the per-launch token or file name to access logs.
            pass

        def do_HEAD(self):
            self.do_GET(head=True)

        def do_GET(self, head=False):
            host = f"{HOST}:{self.server.server_port}"
            path = self.path.partition("?")[0]
            if (
                self.headers.get("Host") != host
                or self.headers.get("Origin", "http://" + host) != "http://" + host
                or not path.startswith(prefix)
            ):
                self.send_error(404)
                return
            name = path[len(prefix) :]
            filename = None
            if name == "__document__" and document is not None:
                filename, data = document
                mime = "application/octet-stream"
            elif name in files:
                mime, data = files[name]
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("X-Content-Type-Options", "nosniff")
            if filename:
                self.send_header("X-Office-Lite-Name", filename)
                self.send_header("Content-Disposition", "attachment")
            self.end_headers()
            if not head:
                with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                    self.wfile.write(data)

    return Local


@contextlib.contextmanager
def serve(site, source=None, read_only=False):
    # The same manifest and digest checks gate both desktop and registry builds.
    assets = validate(site)
    files = {
        name: (TYPES[Path(name).suffix], (site / name).read_bytes())
        for name in ["index.html", *assets]
    }
    document = snapshot(source) if source is not None else None
    params = {}
    if document is not None:
        params["open"] = "local"
    if read_only:
        params["readonly"] = "1"
    query = "?" + urllib.parse.urlencode(params) if params else ""
    prefix = "/" + secrets.token_hex(16) + "/"
    with http.server.ThreadingHTTPServer(
        (HOST, 0), handler(prefix, files, document)
    ) as server:
        thread = threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True
        )
        thread.start()
        try:
            yield f"http://{HOST}:{server.server_port}{prefix}index.html{query}"
        finally:
            server.shutdown()
            thread.join()


def application():
    for binary in (
        "google-chrome",
        "google-chrome-stable",
        "chrome",
        "msedge",
        "microsoft-edge",
        "chromium",
        "chromium-browser",
    ):
        path = shutil.which(binary)
        if path:
            return path
    if sys.platform == "darwin":
        for name in ("Google Chrome", "Microsoft Edge", "Chromium"):
            for folder in (Path("/Applications"), Path.home() / "Applications"):
                path = folder / (name + ".app") / "Contents/MacOS" / name
                if path.is_file() and os.access(path, os.X_OK):
                    return str(path)
    if os.name == "nt":
        for name in (
            "Google/Chrome/Application/chrome.exe",
            "Microsoft/Edge/Application/msedge.exe",
        ):
            for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
                if os.environ.get(key):
                    path = Path(os.environ[key]) / name
                    if path.is_file():
                        return str(path)
    return None


def launch(url, work, browser):
    app = application() if browser == "auto" else None
    if app:
        # A private profile makes the process lifetime match this app window.
        # Browser tabs opened by the user never share this process.
        command = [
            app,
            "--app=" + url,
            "--user-data-dir=" + str(work / "profile"),
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-mode",
            "--disable-background-networking",
            "--disable-sync",
        ]
        with subprocess.Popen(command) as child:
            try:
                return child.wait()
            except KeyboardInterrupt:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                raise

    if browser == "serve" or not webbrowser.open_new(url):
        print(url, flush=True)
    print("按 Ctrl+C 停止本次 Office Lite 本地服务。", flush=True)
    # No child process handle exists for a user-managed system browser.
    threading.Event().wait()
    return 0


def prepare(args, work):
    if args.site:
        return args.site.resolve()
    site = work / "site"
    command = [sys.executable, str(WEB / "build.py"), str(site)]
    if args.fonts_dir:
        command.extend(["--fonts-dir", str(args.fonts_dir.resolve())])
    if args.offline:
        command.append("--offline")
    subprocess.run(command, check=True)
    return site


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, help="已有的本地发布目录，跳过构建")
    parser.add_argument("--open", dest="source", type=Path, help="启动时打开的本地文档")
    parser.add_argument("--read-only", action="store_true", help="以只读模式打开")
    parser.add_argument("--fonts-dir", type=Path, help="构建用的本地 Scoop UI 字体目录")
    parser.add_argument("--offline", action="store_true", help="使用本地缓存构建")
    parser.add_argument(
        "--browser",
        choices=("auto", "system", "serve"),
        default="auto",
        help="自动选择应用窗口、使用系统浏览器或仅提供本地访问地址",
    )
    args = parser.parse_args(argv)
    if not args.site and args.offline and not args.fonts_dir:
        parser.error("离线构建需要指定 --fonts-dir")
    try:
        with tempfile.TemporaryDirectory(prefix="scoop-office-lite-") as folder:
            work = Path(folder)
            site = prepare(args, work)
            with serve(site, args.source, args.read_only) as url:
                return launch(url, work, args.browser)
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"无法启动 Office Lite。{exc}\n")


if __name__ == "__main__":
    sys.exit(main())
