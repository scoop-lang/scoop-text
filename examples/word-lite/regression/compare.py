"""Compare native Word Lite pages to a fixed Word reference. No DOCX decoding here."""

import argparse
import base64
import hashlib
import json
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from PIL import Image, ImageChops, ImageOps
from word import HERE, fixtures, refresh

BASELINE = HERE / "word-mac.json"
GRID = (16, 24)


def ink(page):
    # Each bin records mean ink, avoiding sensitivity to individual antialiased pixels.
    return (
        ImageOps.invert(page.convert("L")).resize(GRID, Image.Resampling.BOX).tobytes()
    )


def score(expected, actual):
    reference = Image.frombytes("L", GRID, base64.b64decode(expected))
    target = Image.frombytes("L", GRID, actual)
    delta = sum(ImageChops.difference(reference, target).tobytes())
    return delta / max(1, sum(reference.tobytes()) + sum(actual))


def text_rows(page):
    """Group visible PDF glyphs by baseline and then by x, including table cells.
    Keep a digest of the ordered lines so a word moved across a break is observable.
    """
    chars = sorted(
        (round(float(page.height) - c["matrix"][5], 2), round(c["x0"], 2), c["text"])
        for c in page.chars
        if c["text"].strip()
    )
    rows = []
    for y, x, text in chars:
        if not rows or y - rows[-1][0] > 0.8:
            rows.append((y, []))
        rows[-1][1].append((x, text))
    lines = ["".join(t for _, t in sorted(row)) for _, row in rows]
    normalized = unicodedata.normalize("NFKC", "\n".join(lines))
    return {
        "rows": [[min(row)[0], y] for y, row in rows],
        "line_text": hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
    }


def profile(image, height):
    """Mean ink in 2 pt horizontal strips, independent of the renderer's resolution."""
    return (
        ImageOps.invert(image.convert("L"))
        .resize((1, height), Image.Resampling.BOX)
        .tobytes()
    )


def profile_error(original, actual):
    return sum(abs(a - b) for a, b in zip(original, actual, strict=True)) / max(
        1, sum(original) + sum(actual)
    )


def horizontal_edges(page):
    # Word represents a table rule with thin filled rectangles between intersections.
    return sorted(
        [
            [round(r[k], 2) for k in ("x0", "top", "x1")]
            for r in page.rects
            if 0 < r["height"] <= 2 and r["width"] > 2
        ]
    )


def edge_error(expected, actual):
    # Compare both endpoints of every horizontal segment with the same Word page.
    return max(
        (
            min(
                (max(abs(x - y) for x, y in zip(a, b, strict=True)) for b in actual),
                default=1e6,
            )
            for a in expected
        ),
        default=0.0,
    )


def word_reference(directory, paths, exported=False):
    import pdfplumber

    prefix = "export-" if exported else ""
    version = (directory / (prefix + "version.txt")).read_text().strip()
    data = {"word": version, "samples": {}}
    for path in paths.values():
        pdf = directory / (prefix + path.stem + ".pdf")
        pages = []
        with pdfplumber.open(pdf) as doc, tempfile.TemporaryDirectory() as work:
            subprocess.run(
                ["pdftoppm", "-r", "96", "-png", pdf, Path(work) / "page"], check=True
            )
            images = sorted(
                Path(work).glob("page-*.png"), key=lambda x: int(x.stem[5:])
            )
            for page, png in zip(doc.pages, images, strict=True):
                with Image.open(png) as image:
                    record = {
                        "size": image.size,
                        **text_rows(page),
                        "profile": base64.b64encode(
                            profile(image, round(float(page.height) / 2))
                        ).decode("ascii"),
                        "ink": base64.b64encode(ink(image)).decode("ascii"),
                    }
                if edges := horizontal_edges(page):
                    record["edges"] = edges
                if path.stem == "ScoopRiver800":
                    record["stations"] = [
                        int(x) for x in re.findall(r"站点\s*(\d+)", page.extract_text())
                    ]
                if path.stem == "DiffFirstPageHeadFoot":
                    record["bands"] = [
                        [x["text"], round(x["x0"], 2), round(x["top"], 2)]
                        for x in page.extract_words()
                        if x["bottom"] < 72 or x["top"] > float(page.height) - 72
                    ]
                if page.images:
                    record["images"] = [
                        [round(i[k], 2) for k in ("x0", "top", "width", "height")]
                        for i in page.images
                    ]
                pages.append(record)
        data["samples"][path.stem] = pages
    return data


def check_content(name, doc, layout, check):
    paras = doc["paragraphs"]
    rows = [p["row"] for p in paras if "row" in p]
    starts = [row for row in rows if row[0]]
    check(len(doc["text"].split("\n")) == len(paras), "paragraph boundaries")
    check("decoration" in doc, "source header/footer mode")
    if name == "sample":
        check(layout["margins"] == [120, 96, 120, 96], "independent margins")
        check(paras[0]["spacing"][5] == 1.15, "paragraph style line spacing")
        check(doc["runs"][0][2][8][0] == "Calibri", "default font")
        check(sum(p[1] for p in layout["pieces"]) == 19, "body line count")
    elif name == "heading123":
        check([p["style"][5] for p in paras] == [1, 0, 2, 0, 3, 0], "outline")
        for text, pt in zip(("First", "Second", "Third"), (16, 13, 12)):
            start = doc["text"].encode().index(text.encode())
            run = next(r[2] for r in doc["runs"] if r[0] <= start < r[1])
            check(run[1] == 700 and abs(run[0] * 0.75 - pt) < 0.01, "heading " + text)
    elif name == "ComplexNumberedLists":
        check(
            layout["markers"]
            == [x + "." for x in "1 2 a b c 3 4 1 2 3 10 11 12 13".split()],
            "counter, restart, continuation or format",
        )
    elif name == "table-alignment":
        check(
            len(starts) == 6 and len(layout["cells"]) == 54, "six independent 3x3 grids"
        )
        for group, edge in enumerate([72, 72, 72, 153.925, 235.85, 235.85]):
            cells = layout["cells"][group * 9 : group * 9 + 3]
            check(abs(cells[0][1] * 0.75 - edge) < 0.25, f"grid {group} left edge")
            check(abs(sum(c[3] for c in cells) * 0.75 - 304.15) < 0.25, "grid width")
            check(all(c[5].upper() == "E97132" for c in cells), "orange fill")
    elif name == "IllustrativeCases":
        check(len(starts) == 8, "eight tables")
        # The sixth grid in this file is 117 twips narrower in its first column.
        widths = [[round(x * 15) for x in row[7]] for row in starts]
        check(
            widths == [[3663 if i == 5 else 3780, 2160, 2160] for i in range(8)],
            "unequal columns",
        )
        check(
            any("\u2028" in p[6] for p in layout["pieces"]), "multiple cell paragraphs"
        )
        check(
            any(p[0] == 4 and p[6].startswith("Mary") for p in layout["pieces"]),
            "last table page",
        )
    elif name == "WithGIF":
        check(
            "[图形]" not in doc["text"] and len(layout["images"]) == 1,
            "image placeholder",
        )
        check(doc["floats"][0][8:10] == ["wrapNone", True], "overlay wrap and layer")
        check(
            base64.b64decode(doc["floats"][0][7]).startswith(b"GIF"), "embedded bytes"
        )
    elif name == "table_footnotes":
        check(
            "slove1" in doc["text"] and "snoska" in layout["notes"],
            "note reference and body",
        )
    elif name == "DiffFirstPageHeadFoot":
        header, footer, title, *_ = doc["decoration"]
        check(
            title and header[0] != header[1] and footer[0] != footer[1],
            "first-page variants",
        )
        check(
            header[0][0][0].count("\t") == 2 and footer[0][0][0].count("\t") == 2,
            "three header/footer zones",
        )
        for band in (header, footer):
            check(
                band[0][0][7] == [[234, "center"], [468, "right"]] and band[0][0][8],
                "position tabs",
            )
    elif name == "WordLite":
        check([o[4] for o in doc["objects"]] == ["审阅"], "custom inline component")
        check(any(p["flow"][4] == 2 for p in paras), "two-column section")
        check("{PAGE}" in doc["decoration"][1][0][0][0], "dynamic page field")
    elif name == "ScoopRiver800":
        check(len(paras) == 800, "long document size")


def inspect(path, folder, reference):
    stem = path.stem
    layout = json.loads((folder / f"{stem}.layout.json").read_text(encoding="utf-8"))
    doc = json.loads((folder / f"{stem}.wordlite.json").read_text(encoding="utf-8"))
    failures = []

    def check(ok, message):
        if not ok:
            failures.append(message)

    check(layout["pages"] == len(reference), "page count")
    check_content(stem, doc, layout, check)
    errors = []
    strips = []
    cell_edges = []
    for n, word_page in enumerate(reference[: layout["pages"]], 1):
        with Image.open(folder / f"{stem}-{n}.png") as image:
            check(
                all(abs(v / 2 - w) <= 2 for v, w in zip(image.size, word_page["size"])),
                f"sheet {n}",
            )
            errors.append(score(word_page["ink"], ink(image)))
            if "profile" in word_page:
                reference_profile = base64.b64decode(word_page["profile"])
                delta = profile_error(
                    reference_profile, profile(image, len(reference_profile))
                )
                strips.append(round(delta, 4))
        cells = [c for c in layout["cells"] if c[0] == n]
        if cells and "edges" in word_page:
            edges = [
                (x * 0.75, y * 0.75, (x + c[3]) * 0.75)
                for c in cells
                for x, y in ((c[1], c[2]), (c[1], c[2] + c[4]))
            ]
            error = edge_error(edges, word_page["edges"])
            check(error <= 1, f"cell borders on page {n} ({error:.2f} pt)")
            cell_edges.append(round(error, 3))
        else:
            cell_edges.append(None)
        if "stations" in word_page:
            stations = [
                int(m[1])
                for p in layout["pieces"]
                if p[0] == n
                if (m := re.match(r"站点\s*(\d+)", p[6]))
            ]
            check(stations == word_page["stations"], f"stations on page {n}")
        if "images" in word_page:
            actual = [[v * 0.75 for v in p[1:]] for p in layout["images"] if p[0] == n]
            check(len(actual) == len(word_page["images"]), "image count")
            for a, b in zip(actual, word_page["images"]):
                check(
                    max(abs(x - y) for x, y in zip(a, b)) < 1, "image anchor or extent"
                )
    # Coarse guard for missing zones or displaced content, independent of count checks.
    check(bool(errors) and max(errors) <= 0.25, "page ink distribution")
    check(max(strips, default=0) <= 0.30, "2 pt strip ink distribution")
    return {
        "word": len(reference),
        "lite": layout["pages"],
        "profile": strips,
        "cell_edges": cell_edges,
        "errors": failures,
        "ink": [round(e, 4) for e in errors],
    }


def verify(exe, folder, reference, paths):
    folder.mkdir(parents=True, exist_ok=True)
    results = {}
    for src in paths.values():
        stem = src.stem
        subprocess.run(
            [exe, "--preview", folder / stem, "--open", src],
            stdout=subprocess.DEVNULL,
            check=True,
            timeout=180,
        )
        results[stem] = inspect(src, folder, reference["samples"][stem])
        result = results[stem]
        print(
            f"{stem:25} Word {result['word']:2}  Lite {result['lite']:2}  "
            f"ink max {max(result['ink'], default=1):.3f}  {result['errors'] or 'OK'}",
            flush=True,
        )
    return results


def check_reopened(folder, other, stem, result):
    label = other.name
    report = stem + ".layout.json"
    if (other / report).read_bytes() != (folder / report).read_bytes():
        result["errors"].append(f"{label} changed geometry")
    identical = []
    for n in range(1, result["lite"] + 1):
        png = f"{stem}-{n}.png"
        if (other / png).is_file() and (other / png).read_bytes() == (
            folder / png
        ).read_bytes():
            identical.append(n)
        else:
            result["errors"].append(f"{label} changed rendering on page {n}")
    result[label + "_identical"] = identical


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="built Word Lite executable")
    parser.add_argument("output", type=Path, help="new output directory")
    parser.add_argument(
        "--check-native",
        action="store_true",
        help="also reopen native JSON and compare geometry",
    )
    parser.add_argument("--pdf-dir", type=Path, help="Word PDF reference directory")
    parser.add_argument(
        "--refresh-word",
        action="store_true",
        help="generate fresh PDF references on macOS",
    )
    parser.add_argument(
        "--check-reimport",
        action="store_true",
        help="also import generated DOCX in Word Lite",
    )
    parser.add_argument(
        "--check-export",
        action="store_true",
        help="also open new DOCX files in Word and Word Lite",
    )
    args = parser.parse_args()
    paths = fixtures()
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    pdf = args.pdf_dir or folder / "Word-PDF"
    if args.refresh_word:
        refresh(pdf)
    if args.pdf_dir or args.refresh_word:
        reference = word_reference(pdf, paths)
        (folder / "reference.json").write_text(json.dumps(reference, indent=2) + "\n")
    else:
        reference = json.loads(BASELINE.read_text())
    results = verify(args.executable.resolve(), folder, reference, paths)
    if args.check_native:
        reopen = folder / "reopened"
        reopen.mkdir()
        for stem, result in results.items():
            subprocess.run(
                [
                    args.executable.resolve(),
                    "--preview",
                    reopen / stem,
                    "--open",
                    folder / (stem + ".wordlite.json"),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                timeout=180,
            )
            check_reopened(folder, reopen, stem, result)
    if args.check_reimport or args.check_export:
        print("Reimporting generated DOCX files", flush=True)
        other = verify(
            args.executable.resolve(),
            folder / "reimported",
            reference,
            {name: folder / path.name for name, path in paths.items()},
        )
        for stem, result in results.items():
            saved = other[stem]
            check_reopened(folder, folder / "reimported", stem, result)
            result["reimport"] = saved["lite"]
            result["reimport_ink"] = saved["ink"]
            result["reimport_profile"] = saved["profile"]
            result["errors"].extend("reimport " + e for e in saved["errors"])
    if args.check_export:
        refresh(pdf, folder)
        second = word_reference(pdf, paths, True)
        (folder / "exported.json").write_text(json.dumps(second, indent=2) + "\n")
        exported = second["samples"]
        for stem, result in results.items():
            result["export"] = len(exported[stem])
            if result["export"] != result["word"]:
                result["errors"].append("Word export page count")
            result["export_ink"] = []
            result["export_rows"] = []
            for n, (a, b) in enumerate(
                zip(reference["samples"][stem], exported[stem]), 1
            ):

                def mismatch(detail):
                    result["errors"].append(f"exported {detail} on page {n}")

                before_edges, after_edges = a.get("edges", []), b.get("edges", [])
                if (
                    max(
                        edge_error(before_edges, after_edges),
                        edge_error(after_edges, before_edges),
                    )
                    > 1
                ):
                    mismatch("horizontal rule position")
                if "rows" in a:
                    same_text = a["line_text"] == b["line_text"]
                    if not same_text:
                        mismatch("line breaks or visible non-space text")
                    if len(a["rows"]) != len(b["rows"]):
                        mismatch("baseline count")
                    shifts = [
                        max(
                            (abs(x[k] - y[k]) for x, y in zip(a["rows"], b["rows"])),
                            default=0,
                        )
                        for k in (0, 1)
                    ]
                    if max(shifts) > 1.0:
                        mismatch("line origin or baseline")
                    result["export_rows"].append(
                        {
                            "count": len(b["rows"]),
                            "same_text": same_text,
                            "dx": round(shifts[0], 2),
                            "dy": round(shifts[1], 2),
                        }
                    )
                if a.get("stations") != b.get("stations"):
                    mismatch("stations")
                if list(a["size"]) != list(b["size"]):
                    mismatch("page dimensions")
                if "bands" in a:
                    before, after = a["bands"], b.get("bands", [])
                    if (
                        not before
                        or len(before) != len(after)
                        or any(
                            x[0] != y[0] or max(abs(x[1] - y[1]), abs(x[2] - y[2])) > 3
                            for x, y in zip(before, after)
                        )
                    ):
                        mismatch("header or footer position")
                original, saved = a.get("images", []), b.get("images", [])
                if len(original) != len(saved) or any(
                    abs(v - w) >= 1
                    for x, y in zip(original, saved)
                    for v, w in zip(x, y)
                ):
                    mismatch("image position or dimensions")
                delta = score(a["ink"], base64.b64decode(b["ink"]))
                result["export_ink"].append(round(delta, 4))
                if delta > 0.25:
                    mismatch("page ink distribution")
    report = {"version": reference["word"], "samples": results}
    (folder / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    for stem, result in results.items():
        if result["errors"]:
            print(stem, result["errors"])
    if any(r["errors"] for r in results.values()):
        raise SystemExit(1)
    print(sum(r["lite"] for r in results.values()), "pages passed")


if __name__ == "__main__":
    main()
