"""Build Office Lite from the checked out Office formats and published dependencies."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import tomllib
from release_tree import release_id

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TARGET = "wasm32-unknown-wasmgc"
FONT = "NotoSansCJKsc-Regular.otf"
FONT_SOURCE = (
    "https://raw.githubusercontent.com/scoop-lang/scoop-ui/"
    "a3ad4359d9dff2864c3b470931715d4c21eed695e4e082f5f734c600a9a5b2fb/"
    "src/scoop.ui.component/examples/shadcn/web/fonts/"
)
FONT_FILES = {
    "Gallery-"
    + FONT: "2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b",
    "Noto-LICENSE.txt": "6a73f9541c2de74158c0e7cf6b0a58ef774f5a780bf191f2d7ec9cc53efe2bf2",
}


def toolchain():
    if "SCOOP_SYSROOT" in os.environ:
        return Path(os.environ["SCOOP_SYSROOT"]).resolve()
    details = subprocess.check_output(["scoopup", "show"], text=True)
    return Path(next(s[6:] for s in details.splitlines() if s.startswith("Root: ")))


def fonts(work, local):
    for name, digest in FONT_FILES.items():
        path = work / name.removeprefix("Gallery-")
        if local:
            shutil.copyfile(local / name, path)
        else:
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "4",
                    "--retry-all-errors",
                    FONT_SOURCE + name,
                    "-o",
                    path,
                ],
                check=True,
            )
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected font or license: {name}")


def packages(project, cache, candidates):
    lock = tomllib.loads((project / "Cone.lock").read_text())
    (resolution,) = lock["resolutions"]
    if resolution["target"] != TARGET or resolution["purpose"] != "production":
        raise ValueError("Expected one production WebAssembly graph")
    result = {}
    for node in resolution["nodes"]:
        source = node["source"]
        coordinate = node["coordinate"]
        if coordinate == resolution["root-coordinate"] or source["kind"] == "sysroot":
            continue
        group, name, version = coordinate.split(":")
        if (
            source["kind"] == "path"
            and group == "scoop"
            and (name in office_members() or name in candidates)
        ):
            path = (project / source["path"]).resolve()
            if path != project.parent.resolve() / name:
                raise ValueError(f"Unexpected Office dependency: {path}")
            result[name] = path
            continue
        if source.get("registry") != "https://registry.scoop-lang.org/":
            raise ValueError(f"Unpublished dependency: {coordinate}")
        # Scoop 0.1.10 uses registry-v6/<registry-id>/src/<group>/<name>/<version>.
        (path,) = (cache / "registry-v6").glob(f"*/src/{group}/{name}/{version}")
        result[name] = path
    return result


def notices(work, bundle, sdk, dependencies):
    directory = bundle / "licenses"
    directory.mkdir()
    shutil.copyfile(work / "Noto-LICENSE.txt", directory / "Noto-LICENSE.txt")
    shutil.copyfile(HERE / "about.html", directory / "index.html")
    with ZipFile(directory / "notices.zip", "w") as archive:

        def add(name, path):
            # Stable timestamps keep identical assets at the same URL.
            archive.writestr(
                ZipInfo(name), path.read_bytes(), compress_type=ZIP_DEFLATED
            )

        add("Cone.lock", work / "project/Cone.lock")
        add("Noto-LICENSE.txt", work / "Noto-LICENSE.txt")
        add("scoop/VERSION", sdk / "VERSION")
        for license_file in sorted(ROOT.glob("LICENSE-*")):
            add(license_file.name, license_file)
            for member in office_members():
                add(member + "/" + license_file.name, license_file)
        for name, root in {"scoop": sdk / "share/licenses", **dependencies}.items():
            for path in sorted(root.rglob("*")):
                if not path.is_file():
                    continue
                rel = path.relative_to(root)
                if (
                    name == "scoop"
                    or rel.parts[0].lower() == "licenses"
                    or path.name.lower().startswith(
                        (
                            "license",
                            "licence",
                            "notice",
                            "copying",
                            "copyright",
                            "unicode-license",
                        )
                    )
                ):
                    add(f"{name}/{rel.as_posix()}", path)
        included = archive.namelist()
        for prefix in (
            "scoop.office.docx/",
            "scoop.office.xlsx/",
            "scoop.office.pptx/",
            "scoop.text.layout.skia/",
            "scoop/",
        ):
            if not any(
                name.startswith(prefix) and name != "scoop/VERSION" for name in included
            ):
                raise ValueError(f"Missing notices for {prefix}")


def office_members():
    workspace = tomllib.loads((ROOT / "Cone.toml").read_text())["workspace"]
    return [
        Path(d).name
        for d in workspace["members"]
        if d
        in (
            "src/scoop.office",
            "src/scoop.document.editing",
            "src/scoop.document.view",
            "src/scoop.document.layout",
            "src/scoop.document.editor",
            "src/scoop.text.layout",
            "src/scoop.text.layout.skia",
        )
        or (d.startswith("src/scoop.office.") and d != "src/scoop.office.editing")
    ]


def prepare_project(project):
    # Stage only first-party Office sources at the same revision as the app.
    # No test fixtures, compiler outputs or parent workspace overrides are copied.
    members = office_members()
    for member in members:
        folder = project.parent / member
        source = ROOT / "src" / member
        shutil.copytree(source / "src", folder / "src", dirs_exist_ok=True)
        if member == "scoop.text.layout.skia":
            shutil.copytree(source / "native", folder / "native", dirs_exist_ok=True)
            shutil.copyfile(source / "UNICODE-LICENSE.txt", folder / "UNICODE-LICENSE.txt")
        for file in ("Cone.toml", "README.md"):
            shutil.copyfile(source / file, folder / file)
    # The editor and Skia adapter share this checkout's layout engine.
    # Only the manifests in the temporary build tree are rewritten.
    for member in members:
        manifest = project.parent / member / "Cone.toml"
        dependencies, _, tests = manifest.read_text().partition("[test-dependencies]")
        # The Skia adapter also declares its target-specific native bridge.
        source = dependencies
        if "[native]" in tests:
            source += "[native]" + tests.partition("[native]")[2]
        for dep in tomllib.loads(source)["dependencies"].values():
            if (
                isinstance(dep, dict)
                and "path" in dep
                and Path(dep["path"]).name not in members
            ):
                source = source.replace(
                    '{ path = "'
                    + dep["path"]
                    + '", version = "'
                    + dep["version"]
                    + '" }',
                    '"' + dep["version"] + '"',
                )
        manifest.write_text(source)
    for subdir in ("src", "native"):
        shutil.copytree(HERE / subdir, project / subdir)
    # The opening example is an application asset shared by the two demos.
    shutil.copyfile(
        HERE.parent / "word-lite/src/sample.scoop", project / "src/sample.scoop"
    )
    manifest = (HERE / "Cone.toml").read_text().replace('"../../src/', '"../')
    (project / "Cone.toml").write_text(manifest)


def stage_candidates(project, pdf):
    # PRs can precede both the text and PDF releases. Keep native inputs and
    # platform-specific sources in the standalone copies used by the editor.
    candidates = {
        "scoop.text": ROOT,
        "scoop.text.layout.ui": ROOT,
        "scoop.text.layout.compat": ROOT,
        "scoop.pdf.writer": pdf,
    }
    with (project / "Cone.toml").open("a") as manifest:
        # The example already has an [overrides] table for scoop.text.layout.
        for name, root in candidates.items():
            dest = project.parent / name
            shutil.copytree(
                root / "src" / name,
                dest,
                ignore=shutil.ignore_patterns("tests", "target", "Cone.lock"),
            )
            for license_file in root.glob("LICENSE-*"):
                shutil.copyfile(license_file, dest / license_file.name)
            print(f'"scoop:{name}" = {{ path = "../{name}" }}', file=manifest)
    return candidates


def stage_sdk(work, sdk, graphics):
    # Local Skia adapters use the same headers as the resolved graphics archive.
    includes = tomllib.loads((graphics / "Cone.toml").read_text())["native"]["include"]
    (headers,) = (
        entry["path"]
        for entry in includes
        if isinstance(entry, dict)
        and entry.get("when", {}).get("env") == "wasmgc"
        and Path(entry["path"]).parent == Path("native/headers/skia")
    )
    staged = work / "sdk"
    shutil.copytree(sdk, staged)
    shutil.copytree(graphics / headers, staged / "lib" / TARGET / "include/skia")
    return staged


def compile_word_lite(work, bundle, offline, pdf):
    sdk = toolchain()
    project = work / "project"
    prepare_project(project)
    candidates = stage_candidates(project, pdf) if pdf else {}
    cache = Path(os.environ.get("SCOOP_PACKAGE_CACHE_DIR", work / "packages")).resolve()
    flags = ["--target", TARGET, "--sysroot", sdk]
    # Both source packages and target-specific static libraries must be cached.
    pm_flags = [*flags, "--package-cache-dir", cache]
    if offline:
        pm_flags.append("--offline")
    for command in ("resolve", "fetch"):
        subprocess.run(["scoop", "pm", command, project, *pm_flags], check=True)
    dependencies = packages(project, cache, candidates)
    sdk = stage_sdk(work, sdk, dependencies["scoop.graphics"])
    flags = ["--target", TARGET, "--sysroot", sdk]
    subprocess.run(
        [
            "scoop",
            "build",
            project,
            *flags,
            "--package-cache",
            cache,
            "--frozen",
            "--release",
            "--web-resource",
            work / FONT,
            "-o",
            work / "engine.web",
        ],
        check=True,
    )
    # Scoop also writes lock files and build records next to the output.
    # Only the public Web application directory belongs in the release.
    shutil.copytree(work / "engine.web", bundle / "engine.web")
    notices(work, bundle, sdk, dependencies)


def stage(site, bundle):
    for path in (HERE / "web").iterdir():
        if path.suffix in (".mjs", ".css", ".svg"):
            shutil.copyfile(path, bundle / path.name)
    sizes = {}
    for folder in ("engine.web",):
        directory = bundle / folder
        names = ["app.wasm", "native.wasm", "resources.json", *json.loads((directory / "resources.json").read_text())]
        sizes[folder] = {name: (directory / name).stat().st_size for name in names}
    loader = (HERE / "web/loading.mjs").read_text()
    if "/*sizes*/{}" not in loader:
        raise RuntimeError("Missing loading manifest placeholder")
    (bundle / "loading.mjs").write_text(loader.replace("/*sizes*/{}", json.dumps(sizes)))
    release = "releases/" + release_id(bundle)
    html = (HERE / "web/index.html").read_text()
    (site / "releases").mkdir(parents=True)
    shutil.copytree(bundle, site / release)
    (site / "index.html").write_text(html.replace('="./', f'="./{release}/'))
    print(f"Built {site} ({release})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="new, empty output directory")
    parser.add_argument(
        "--fonts-dir", type=Path, help="reuse the pinned Scoop UI Gallery fonts"
    )
    parser.add_argument(
        "--offline", action="store_true", help="use the local package and font caches"
    )
    parser.add_argument(
        "--pdf-checkout",
        type=Path,
        help="preview the text workspace with this checkout of scoop-pdf",
    )
    args = parser.parse_args()
    if args.offline and not args.fonts_dir:
        parser.error("--offline requires --fonts-dir")
    if args.site.exists() and any(args.site.iterdir()):
        parser.error("output directory must be empty")
    with tempfile.TemporaryDirectory(prefix="scoop-word-lite-") as tmp:
        work = Path(tmp)
        bundle = work / "bundle"
        bundle.mkdir()
        fonts(work, args.fonts_dir)
        compile_word_lite(work, bundle, args.offline, args.pdf_checkout)
        stage(args.site, bundle)


if __name__ == "__main__":
    main()
