"""Desktop launcher tests using only a temporary release and the loopback socket."""

import http.client
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from urllib.parse import parse_qs, unquote, urlsplit

import run
from publish import validate
from release_tree import ASSETS, OFFICE_ASSETS, release_id


class Desktop(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name).resolve()
        self.site = root / "site"
        bundle = self.site / "releases" / "draft"
        for name in ASSETS:
            path = bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(name.encode("utf-8"))
        self.prefix = release_id(bundle)
        bundle.rename(bundle.parent / self.prefix)
        (self.site / "index.html").write_text(
            f'<script src="./releases/{self.prefix}/editor.mjs"></script>', "utf-8"
        )
        self.local = root / "项目 01#.odt"
        self.local.write_bytes(b"selected")

    def test_office_ports_must_be_in_the_release_digest(self):
        bundle = self.site / "releases" / self.prefix
        for name in OFFICE_ASSETS - ASSETS:
            path = bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)
        assets = set(OFFICE_ASSETS)
        for entrypoint, module in (
            ("slides.mjs", "presentation.mjs"),
            ("sheet.mjs", "charts.mjs"),
            ("editor.mjs", "text-sources.mjs"),
            ("workspace.mjs", "workbook-sources.mjs"),
        ):
            (bundle / entrypoint).write_text(f'import "./{module}";')
            with self.assertRaisesRegex(ValueError, "Missing or unexpected"):
                validate(self.site, OFFICE_ASSETS)
            (bundle / module).write_text(module)
            assets.add(module)
            new = bundle.parent / release_id(bundle, assets)
            bundle.rename(new)
            bundle = new
            (self.site / "index.html").write_text(
                f'<script src="./releases/{bundle.name}/editor.mjs"></script>'
            )
            self.assertEqual(len(validate(self.site, OFFICE_ASSETS)), len(assets))
        (bundle / "text-sources.mjs").write_text("changed")
        with self.assertRaisesRegex(ValueError, "contents changed"):
            validate(self.site, OFFICE_ASSETS)

    def request(self, url, path, headers=None, method="GET"):
        with self.subTest(path=path):
            conn = http.client.HTTPConnection(url.hostname, url.port, timeout=3)
            try:
                conn.request(method, path, headers=headers or {})
                response = conn.getresponse()
                return response.status, response.headers, response.read()
            finally:
                conn.close()

    def test_named_file_is_a_private_snapshot(self):
        with run.serve(self.site, self.local, True) as location:
            url = urlsplit(location)
            self.assertEqual(url.hostname, "127.0.0.1")
            self.assertRegex(url.path, r"^/[0-9a-f]{32}/index\.html$")
            self.assertEqual(
                parse_qs(url.query), {"open": ["local"], "readonly": ["1"]}
            )
            self.assertNotIn(self.local.name, unquote(location))
            directory = url.path.removesuffix("index.html")
            path = directory + "__document__"
            self.local.write_bytes(b"changed")
            status, headers, body = self.request(url, path)
            self.assertEqual((status, body), (200, b"selected"))
            self.assertEqual(unquote(headers["X-Office-Lite-Name"]), self.local.name)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertEqual(self.request(url, path, method="HEAD")[2], b"")
            self.assertEqual(self.request(url, path, method="POST")[0], 501)
            for name in ("/", "/__document__", directory, directory + "%2e%2e/test"):
                self.assertEqual(self.request(url, name)[0], 404)
            for headers in (
                {"Host": "example.invalid"},
                {"Origin": "https://example.invalid"},
            ):
                self.assertEqual(self.request(url, path, headers=headers)[0], 404)
        with run.serve(self.site) as other:
            self.assertNotEqual(urlsplit(other).path, url.path)

    def test_asset_types_and_no_implicit_document(self):
        with run.serve(self.site) as location:
            url = urlsplit(location)
            self.assertEqual(url.query, "")
            directory = url.path.removesuffix("index.html")
            self.assertEqual(self.request(url, url.path)[0], 200)
            self.assertEqual(self.request(url, directory + "__document__")[0], 404)
            for name in sorted(ASSETS):
                status, headers, content = self.request(
                    url, directory + f"releases/{self.prefix}/{name}"
                )
                self.assertEqual(status, 200)
                self.assertEqual(headers["Content-Type"], run.TYPES[Path(name).suffix])
                self.assertEqual(content, name.encode("utf-8"))

    def test_invalid_files_abort_before_opening_browser(self):
        with self.assertRaises(ValueError):
            run.snapshot(self.local.parent)
        with mock.patch.object(run, "MAX_BYTES", 2), self.assertRaises(ValueError):
            run.snapshot(self.local)
        (self.site / "unrelated").write_bytes(b"unrelated")
        with self.assertRaises(ValueError), run.serve(self.site):
            self.fail("Unexpected file served")

    def test_reuses_build_and_cleans_its_own_profile(self):
        with (
            mock.patch.object(run, "application", return_value="/mock/chrome"),
            mock.patch.object(run.subprocess, "Popen") as launch,
        ):
            launch.return_value.__enter__.return_value.wait.return_value = 0
            result = run.main(
                ["--site", str(self.site), "--open", str(self.local), "--read-only"]
            )
            self.assertEqual(result, 0)
            command = launch.call_args.args[0]
            self.assertEqual(command[0], "/mock/chrome")
            self.assertRegex(
                command[1],
                r"^--app=http://127\.0\.0\.1:\d+/[0-9a-f]{32}/index\.html\?open=local&readonly=1$",
            )
            temp = Path(command[2].removeprefix("--user-data-dir=")).parent
            self.assertFalse(temp.exists())
            self.assertTrue(self.local.exists())
            self.assertTrue(self.site.exists())

    def test_forwards_offline_options_to_web_builder(self):
        args = run.argparse.Namespace(site=None, fonts_dir=self.site, offline=True)
        with mock.patch.object(run.subprocess, "run") as execute:
            output = run.prepare(args, self.local.parent)
            execute.assert_called_once_with(
                [
                    run.sys.executable,
                    str(run.WEB / "build.py"),
                    str(output),
                    "--fonts-dir",
                    str(self.site),
                    "--offline",
                ],
                check=True,
            )


if __name__ == "__main__":
    unittest.main()
