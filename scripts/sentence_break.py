"""Regenerate Unicode 18 sentence properties and conformance inputs from the UCD.

Usage: python3 scripts/sentence_break.py <ucd/auxiliary directory>
Data terms: src/scoop.text/UNICODE-LICENSE.txt.
"""
from hashlib import sha256
from pathlib import Path
import struct
import sys

CONE = Path(__file__).resolve().parents[1] / "src/scoop.text"
SHA = {
    "SentenceBreakProperty.txt": "0ac10c9d6dca3b33ac695ff0968f26356465a51626950c463b3dce8fa07e61cc",
    "SentenceBreakTest.txt": "84ca7516e7bd1203ab7e8d888ae77f0a0af0a254d10e09a2847000588848885c",
}
# Keep in sync with the decoder in sentence.scoop. Other is the UCD default.
CLASSES = "Other CR LF Extend Sep Format Sp Lower Upper OLetter Numeric ATerm STerm Close SContinue".split()


def lines(directory, name):
    raw = (directory / name).read_bytes()
    if sha256(raw).hexdigest() != SHA[name]:
        raise ValueError(f"Expected Unicode 18.0.0 {name}")
    for line in raw.decode().splitlines():
        data = line.partition("#")[0].strip()
        if data:
            yield data


def properties(directory):
    values = bytearray(0x110000)
    for line in lines(directory, "SentenceBreakProperty.txt"):
        span, name = map(str.strip, line.split(";"))
        bounds = span.split("..")
        first, last = int(bounds[0], 16), int(bounds[-1], 16)
        values[first:last + 1] = bytes([CLASSES.index(name)]) * (last + 1 - first)
    # A 16-bit page number for every 256 code points, then the distinct pages.
    ids = {}
    index = bytearray()
    for start in range(0, len(values), 256):
        page = bytes(values[start:start + 256])
        index += struct.pack("<H", ids.setdefault(page, len(ids)))
    return index + b"".join(ids)


def examples(directory):
    result = bytearray()
    for line in lines(directory, "SentenceBreakTest.txt"):
        text = bytearray()
        breaks = []
        for token in line.split():
            if token == "÷":
                breaks.append(len(text))
            elif token != "×":
                text.extend(chr(int(token, 16)).encode())
        result += struct.pack("<HH", len(text), len(breaks))
        result += text
        result += struct.pack(f"<{len(breaks)}H", *breaks)
    return result


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    table, cases = properties(directory), examples(directory)
    (CONE / "src/sentence-properties.bin").write_bytes(table)
    (CONE / "tests/sentence-cases.bin").write_bytes(cases)
