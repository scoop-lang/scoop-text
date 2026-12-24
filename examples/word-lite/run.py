"""Run Word Lite with this checkout's Cones and the matching Skia header set."""

import argparse
import os
import plistlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

from performance import (
    summarize,
    summarize_opening,
    summarize_navigation,
    summarize_continuity,
)


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def prepare_sdk(root, host, cache, work, ui, offline):
    relative = Path("lib", host, "include", "skia")
    if (root / relative / "include/core/SkCanvas.h").is_file():
        return root
    deps = tomllib.loads((HERE / "Cone.toml").read_text("utf-8"))["dependencies"]
    version = deps["scoop:scoop.graphics"]
    sdk = work / "sdk"
    shutil.copytree(root, sdk)
    for package in cache.glob(f"registry-v6/*/src/scoop/scoop.graphics/{version}"):
        headers = package / "native/headers/skia" / host
        if (headers / "include/core/SkCanvas.h").is_file():
            shutil.copytree(headers, sdk / relative, dirs_exist_ok=True)
            return sdk
    if offline or not (ui / ".github/scripts/graphics_headers.py").is_file():
        raise SystemExit(
            f"Missing Skia headers from scoop.graphics {version}. Supply --ui for the CI helper or --sysroot with matching headers."
        )
    sys.path.insert(0, str(ROOT / ".github/scripts"))
    from workspace import prepare_graphics

    prepare_graphics(ui, host, sdk, work, version)
    return sdk


def mac_probe_app(work, host):
    """Give a desktop benchmark a foreground window even from a background shell."""
    exe = (
        HERE
        / "target"
        / host
        / "release"
        / "scoop.examples"
        / "word-lite"
        / "word-lite"
    )
    bundle = work / "WordLiteProbe.app"
    contents = bundle / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    shutil.copy2(exe, contents / "MacOS" / "WordLite")
    (contents / "Info.plist").write_bytes(
        plistlib.dumps(
            {
                "CFBundleExecutable": "WordLite",
                "CFBundleIdentifier": "example.scoop.wordlite.probe",
                "CFBundleName": "Word Lite",
                "CFBundlePackageType": "APPL",
                "CFBundleVersion": "1",
                "NSHighResolutionCapable": True,
            }
        )
    )
    return bundle


def probe_window(cmd, bundle, mode, args):
    if bundle is None:
        return subprocess.check_output(cmd + ["--", *args], text=True)
    # LaunchServices reports launch status. Also verify the child's final record.
    output = bundle.parent / f"{mode}.log"
    errors = bundle.parent / f"{mode}.err"
    subprocess.run(
        [
            "open",
            "-n",
            "-W",
            "--stdout",
            output,
            "--stderr",
            errors,
            bundle,
            "--args",
            *args,
        ],
        check=True,
        timeout=45,
    )
    log = output.read_text(encoding="utf-8") if output.exists() else ""
    if errors.exists():
        sys.stderr.write(errors.read_text(encoding="utf-8"))
    if not any(line.startswith("coverage ") for line in log.splitlines()):
        raise SystemExit(f"Window probe {mode} did not finish.\n{log}")
    return log


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sysroot", type=Path)
    parser.add_argument(
        "--package-cache", type=Path, default=Path.home() / ".scoop/packages"
    )
    parser.add_argument("--ui", type=Path, default=ROOT.parent / "scoop-ui")
    parser.add_argument("--offline", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--test", action="store_true")
    modes.add_argument("--smoke", action="store_true")
    modes.add_argument(
        "--docx-regression",
        type=Path,
        metavar="NEW_DIRECTORY",
        help="Check 10 DOCX fixtures against recorded Word pages",
    )
    parser.add_argument(
        "--refresh-word",
        action="store_true",
        help="Regenerate Word references on macOS",
    )
    parser.add_argument(
        "--check-export", action="store_true", help="Also open generated DOCX in Word"
    )
    modes.add_argument("--preview", type=Path, metavar="OUTPUT_PREFIX")
    modes.add_argument(
        "--benchmark",
        action="store_true",
        help="Measure CPU layout, editing, and drawing",
    )
    modes.add_argument(
        "--continuity-benchmark",
        action="store_true",
        help="Stress preview boundaries and measure source drift during final pagination",
    )
    modes.add_argument(
        "--navigation-benchmark",
        action="store_true",
        help="Jump, scroll and verify distant pages on the table and mixed documents",
    )
    modes.add_argument(
        "--opening-benchmark",
        action="store_true",
        help="Compare full pagination and background pagination on a mixed native file",
    )
    modes.add_argument(
        "--table-benchmark",
        action="store_true",
        help="Measure first content, final pages and interaction in a single large table",
    )
    modes.add_argument(
        "--window-benchmark",
        action="store_true",
        help="Measure accepted frames in a temporary window",
    )
    parser.add_argument(
        "--strict", action="store_true", help="Apply the documented local p95 budgets"
    )
    parser.add_argument(
        "--read-only", action="store_true", help="View without an editing session"
    )
    samples = parser.add_mutually_exclusive_group()
    samples.add_argument(
        "--long", action="store_true", help="Open the 800-paragraph performance sample"
    )
    samples.add_argument(
        "--irregular",
        action="store_true",
        help="Open the variable-height navigation sample",
    )
    samples.add_argument(
        "--mixed",
        action="store_true",
        help="Open the long table, image and inline object sample",
    )
    samples.add_argument(
        "--large-table", action="store_true", help="Open one 2,050-row table"
    )
    samples.add_argument("--open", type=Path, metavar="DOCUMENT")
    samples.add_argument(
        "--convert", nargs=2, type=Path, metavar=("SOURCE", "DESTINATION"),
        help="Convert a text, spreadsheet or presentation file to a new file of the same family",
    )
    samples.add_argument(
        "--advanced",
        action="store_true",
        help="Open the annotated multi-section example",
    )
    samples.add_argument(
        "--editing",
        action="store_true",
        help="Open the editable formulas, revisions and proofreading example",
    )
    args = parser.parse_args()
    opening = args.opening_benchmark or args.table_benchmark
    timed = (
        args.benchmark
        or args.window_benchmark
        or opening
        or args.navigation_benchmark
        or args.continuity_benchmark
    )
    if args.convert:
        if args.read_only or args.preview or args.test or args.smoke or timed or args.docx_regression:
            parser.error("--convert runs without a window or a benchmark")
        source, destination = args.convert
        if not source.is_file() or destination.exists() or destination.is_symlink():
            parser.error("--convert requires an input file and an unused output name")
    if (args.refresh_word or args.check_export) and not args.docx_regression:
        parser.error("--refresh-word and --check-export require --docx-regression")
    if args.strict and not timed:
        parser.error("--strict requires a benchmark")
    if args.read_only and (args.preview or args.test or args.benchmark):
        parser.error("--read-only requires a window")
    if (
        args.advanced
        or args.editing
        or args.long
        or args.irregular
        or args.mixed
        or args.large_table
        or args.open
    ) and (args.test or args.smoke or timed or args.docx_regression):
        parser.error("Choose a document only for a normal window or --preview")
    if (
        args.open
        and args.preview
        and args.open.resolve()
        in {
            Path(str(args.preview.resolve()) + suffix)
            for suffix in (".docx", ".wordlite.json", ".layout.json", ".rtf")
        }
    ):
        parser.error("Choose a different preview prefix to preserve the original")
    show = subprocess.check_output(["scoopup", "show"], text=True)
    info = dict(line.split(": ", 1) for line in show.splitlines() if ": " in line)
    driver = "sco" if os.name == "nt" else "scoop"
    cache = args.package_cache.resolve()
    with tempfile.TemporaryDirectory(prefix="word-lite-") as work:
        sdk = prepare_sdk(
            args.sysroot or Path(info["Root"]),
            info["Host"],
            cache,
            Path(work),
            args.ui,
            args.offline,
        )
        cmd = [
            driver,
            "test" if args.test else "run",
            str(HERE),
            "--release",
            "--sysroot",
            str(sdk.resolve()),
            "--package-cache",
            str(cache),
        ]
        if args.offline:
            cmd.append("--offline")
        if args.docx_regression:
            subprocess.run([driver, "build", *cmd[2:]], check=True)
            binary = (
                HERE
                / "target"
                / info["Host"]
                / "release"
                / "scoop.examples"
                / "word-lite"
                / ("word-lite.exe" if os.name == "nt" else "word-lite")
            )
            check = [
                sys.executable,
                "-B",
                HERE / "regression/compare.py",
                binary,
                args.docx_regression,
                "--check-native",
                "--check-reimport",
            ]
            if args.refresh_word:
                check.append("--refresh-word")
            if args.check_export:
                check.append("--check-export")
            subprocess.run(check, check=True)
            return
        extra = ["--read-only"] if args.read_only else []
        if args.continuity_benchmark:
            fixture = str(Path(work) / "irregular.wordlite.json")
            subprocess.run(cmd + ["--", "--save-irregular", fixture], check=True)
            bundle = (
                mac_probe_app(Path(work), info["Host"])
                if sys.platform == "darwin"
                else None
            )
            logs = []
            for run in range(3):
                log = probe_window(
                    cmd,
                    bundle,
                    f"continuity-{run}",
                    [*extra, "--continuity-benchmark", fixture],
                )
                print(log, end="")
                logs.append(log)
            summarize_continuity(logs, args.read_only, args.strict)
            return
        if args.navigation_benchmark:
            bundle = None
            for kind in ("table", "mixed"):
                fixture = str(Path(work) / f"{kind}.wordlite.json")
                subprocess.run(cmd + ["--", f"--save-{kind}", fixture], check=True)
                if sys.platform == "darwin" and bundle is None:
                    bundle = mac_probe_app(Path(work), info["Host"])
                logs = {}
                for policy in ("sequential", "priority", "paused"):
                    log = probe_window(
                        cmd,
                        bundle,
                        f"{kind}-{policy}",
                        [*extra, "--navigation-benchmark", policy, kind, fixture],
                    )
                    print(log, end="")
                    logs[policy] = log
                summarize_navigation(logs, kind, args.read_only, args.strict)
            return
        if opening:
            kind = "table" if args.table_benchmark else "mixed"
            flag = (
                "--table-benchmark" if args.table_benchmark else "--opening-benchmark"
            )
            fixture = str(Path(work) / f"{kind}.wordlite.json")
            subprocess.run(cmd + ["--", f"--save-{kind}", fixture], check=True)
            bundle = (
                mac_probe_app(Path(work), info["Host"])
                if sys.platform == "darwin"
                else None
            )
            logs = []
            for mode in ("eager", "progressive", "interactive", "stalled"):
                log = probe_window(cmd, bundle, mode, [*extra, flag, mode, fixture])
                print(log, end="")
                if mode in ("eager", "progressive"):
                    logs.append(log)
            summarize_opening(
                logs, args.read_only, args.strict, table=args.table_benchmark
            )
            return
        if args.irregular:
            extra.append("--irregular")
        if args.large_table:
            extra.append("--large-table")
        if args.mixed:
            extra.append("--mixed")
        if args.benchmark:
            extra.append("--benchmark")
        if args.window_benchmark:
            extra.append("--window-benchmark")
        if args.long:
            extra.append("--long")
        if args.smoke:
            extra.append("--smoke")
        if args.preview:
            args.preview.parent.mkdir(parents=True, exist_ok=True)
            # The native launcher parses the output prefix before the sample.
            extra[:0] = ["--preview", str(args.preview.resolve())]
        if args.advanced:
            extra.append("--advanced")
        if args.editing:
            extra.append("--editing")
        if args.open:
            source = args.open.resolve()
            extra.extend(["--open", str(source)])
        if args.convert:
            extra = ["--convert", *(str(p.resolve()) for p in args.convert)]
        launch = cmd + (["--"] + extra if extra else [])
        if timed:
            output = subprocess.check_output(launch, text=True)
            print(output, end="")
            summarize(output, args.window_benchmark, args.read_only, args.strict)
            return
        subprocess.run(launch, check=True)


if __name__ == "__main__":
    main()
