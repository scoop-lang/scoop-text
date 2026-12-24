"""Rebuild Word references from the pinned test files on a Mac with Word."""

import csv
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fixtures():
    with (HERE / "before.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.reader(stream))[1:]
    paths = {file.name: file for file in (HERE / "fixtures").glob("*/*.docx")}
    if len(rows) != 10 or set(paths) != {row[1] for row in rows}:
        raise ValueError("Unexpected fixture list")
    for row in rows:
        path = paths[row[1]]
        if hashlib.sha256(path.read_bytes()).hexdigest() != row[-1].strip():
            raise ValueError(f"Changed fixture {path.name}")
    return paths


def refresh(directory, generated=None):
    directory.mkdir(exist_ok=True, parents=True)
    files = fixtures()
    # Word on macOS prompts for access to individual files in /private/tmp.
    # Keep both paths seen by Apple Events under the user's temporary folder.
    home_tmp = Path.home() / "tmp"
    home_tmp.mkdir(exist_ok=True)
    prefix = "" if generated is None else "export-"
    for reference in sorted(files.values()):
        path = reference if generated is None else generated / reference.name
        # Keep one stable parent. A new directory for each document can
        # trigger a new "Grant File Access" dialog for every PDF export.
        with tempfile.NamedTemporaryFile(
            dir=home_tmp, prefix="scoop-word-", suffix="-" + path.name
        ) as handle:
            source = Path(handle.name)
            with path.open("rb") as doc:
                shutil.copyfileobj(doc, handle)
            handle.flush()
            pdf = source.with_suffix(".pdf")
            if pdf.exists() or pdf.is_symlink():
                raise FileExistsError(pdf)
            try:
                version = subprocess.check_output(
                    ["osascript", HERE / "word.applescript", source, pdf, source.name],
                    text=True,
                    timeout=920,
                ).strip()
                shutil.move(pdf, directory / (prefix + path.stem + ".pdf"))
            finally:
                pdf.unlink(missing_ok=True)
            print(path.name, version, flush=True)
    (directory / (prefix + "version.txt")).write_text(version + "\n", encoding="utf-8")


if __name__ == "__main__":
    import sys

    refresh(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
