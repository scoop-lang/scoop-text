"""Test local workspace members and resolve only third-party code from the registry."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


def members():
    paths = tomllib.loads(Path("Cone.toml").read_text("utf-8"))["workspace"]["members"]
    if not paths:
        raise ValueError("Missing workspace members")
    return {p: tomllib.loads(Path(p, "Cone.toml").read_text("utf-8")) for p in paths}


def prepare_graphics(ui, target, sdk, work, version):
    """Reuse the same header selection as the upstream graphics.text package."""
    sys.path.insert(0, str(ui.resolve() / ".github/scripts"))
    from graphics_headers import download, stage

    facts = {
        "aarch64-unknown-linux-ohos": {"os": "hmos", "arch": "aarch64", "env": "ohos"},
        "aarch64-linux-android": {"os": "android", "arch": "aarch64", "env": "bionic"},
        "x86_64-unknown-linux-gnu": {"os": "linux", "arch": "x86_64", "env": "gnu"},
        "x86_64-pc-windows-msvc-ucrt": {
            "os": "windows",
            "arch": "x86_64",
            "env": "msvc-ucrt",
        },
        "aarch64-apple-darwin": {"os": "darwin", "arch": "aarch64", "env": "none"},
    }
    plan = {
        "matrix": {"include": [{"recipes": ["skia"]}]},
        "targets": [target],
        "facts": {target: facts[target]},
    }
    stage(download(version, work), work, plan, sdk / "lib")


def test_packages(projects, suite):
    if suite == "all":
        return ["--workspace"]
    selected = []
    for data in projects.values():
        cone = data["cone"]
        if suite == "desktop":
            if "scoop:scoop.graphics" not in data.get("dependencies", {}):
                continue
        elif cone["name"].startswith("scoop.office") != (suite == "formats"):
            continue
        selected.extend(["-p", f"{cone['group']}:{cone['name']}"])
    if not selected:
        raise ValueError(f"No packages in suite {suite}")
    return selected


def test(projects, args, work):
    driver = "sco" if os.name == "nt" else "scoop"
    sdk_args = []
    version = {
        data["dependencies"]["scoop:scoop.graphics"]
        for data in projects.values()
        if any(
            isinstance(item, dict) and item.get("sysroot", "").startswith("include/skia")
            for item in data.get("native", {}).get("include", [])
        )
    }
    if version:
        if len(version) != 1:
            raise ValueError("Native packages must select the same graphics headers")
        show = subprocess.check_output(["scoopup", "show"], text=True)
        root = next(line[6:] for line in show.splitlines() if line.startswith("Root: "))
        sdk = work / "sysroot"
        shutil.copytree(root, sdk)
        prepare_graphics(args.ui, args.target, sdk, work, version.pop())
        sdk_args = ["--sysroot", str(sdk)]

    if args.writer:
        # Resolve the candidate outside the partially checked out PDF workspace.
        writer = work / "scoop.pdf.writer"
        shutil.copytree(args.writer, writer)
    workspace = Path("Cone.toml")
    manifests = [workspace]
    test_word_lite = args.suite in ("all", "word-lite", "desktop")
    if test_word_lite:
        manifests.append(Path("examples/word-lite/Cone.toml"))
    originals = {p: p.read_bytes() for p in manifests}
    try:
        # The PDF writer needs graphics, while the reader and layout need this workspace.
        for manifest in manifests:
            with manifest.open("a", encoding="utf-8") as out:
                print("\n[overrides]", file=out)
                for path, data in projects.items():
                    c = data["cone"]
                    location = json.dumps(Path(path).resolve().as_posix())
                    print(
                        f'"{c["group"]}:{c["name"]}" = {{ path = {location} }}',
                        file=out,
                    )
                if args.writer:
                    location = json.dumps(writer.resolve().as_posix())
                    print(f'"scoop:scoop.pdf.writer" = {{ path = {location} }}', file=out)
        if args.target in ("aarch64-linux-android", "aarch64-unknown-linux-ohos"):
            # This adapter has no dependency on the desktop editors or UI packages.
            flags = [
                "-p",
                "scoop:scoop.text.layout.skia",
                "--release",
                "--target",
                args.target,
                *sdk_args,
            ]
            if args.target == "aarch64-unknown-linux-ohos":
                native = Path(os.environ["OHOS_NDK_HOME"]) / "sysroot"
                flags.extend(["--native-sysroot", str(native)])
            subprocess.run([driver, "check", *flags], check=True)
            subprocess.run([driver, "test", "--no-run", *flags], check=True)
            return
        # Large Linux test executables and the linked example have independent
        # build directories on the runners. Keep every workspace member covered.
        if args.suite != "word-lite":
            packages = test_packages(projects, args.suite)
            for command in ("check", "test"):
                subprocess.run([driver, command, *packages, "--release", *sdk_args], check=True)
        if test_word_lite:
            subprocess.run(
                [driver, "test", "examples/word-lite", "--release", *sdk_args],
                check=True,
            )
    finally:
        for path, original in originals.items():
            path.write_bytes(original)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("tags")
    run = commands.add_parser("test")
    run.add_argument("--target", required=True)
    run.add_argument(
        "--suite", choices=("all", "formats", "editors", "word-lite", "desktop"), default="all"
    )
    run.add_argument("--writer", type=Path)
    run.add_argument("--ui", type=Path, required=True)
    args = parser.parse_args()
    projects = members()
    if args.command == "tags":
        tags = []
        for data in projects.values():
            c = data["cone"]
            tags.append(f"{c['group']}/{c['name']}/v{c['version']}")
        print("tags=" + json.dumps(tags))
    else:
        with tempfile.TemporaryDirectory() as work:
            test(projects, args, Path(work))


if __name__ == "__main__":
    main()
