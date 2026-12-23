"""Build Unicode 18 UAX #29 word properties and text-index verification fixtures.

Run python3 scripts/index_data.py /path/to/extracted/ucd using the UCD layout from
https://www.unicode.org/Public/18.0.0/ucd/. License: src/scoop.text/UNICODE-LICENSE.txt.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import struct

from line_break import categories, spans

CONE = Path(__file__).resolve().parents[1] / "src/scoop.text"
CLASSES = (
    "Other ALetter CR Double_Quote Extend ExtendNumLet Format Hebrew_Letter Katakana LF "
    "MidLetter MidNum MidNumLet Newline Numeric Regional_Indicator Single_Quote WSegSpace ZWJ"
).split()

SHA = {
    "auxiliary/WordBreakProperty.txt": "8dbfa17063e11084201f33c3e76d485d3b9166930c71db8e39ed1c9234171aec",
    "auxiliary/GraphemeBreakTest.txt": "b0cf047ee94485bbdc846de2b902f5f8a815f6b674f9d04223cddadd91c9df31",
    "auxiliary/WordBreakTest.txt": "3dd70c071781276067c680d87303f60434adce7b067bd063194af374edad86a5",
    "NormalizationTest.txt": "25a50d816764b04abfb4a646d3eb2b2a803284c3873d9a06757b94fe4513dde3",
}


def cases(directory, name):
    data = (directory / name).read_bytes()
    if sha256(data).hexdigest() != SHA[name]:
        raise ValueError(f"Expected Unicode 18.0.0 {name}")
    for content in data.decode().splitlines():
        line = content.partition("#")[0].strip()
        if line:
            yield line


def properties(directory):
    # Low 7 bits = Word_Break, high bit = Extended_Pictographic, independent of Word_Break.
    table = bytearray(0x110000)
    for line in cases(directory, "auxiliary/WordBreakProperty.txt"):
        spec, name = map(str.strip, line.split(";"))
        bounds = spec.split("..")
        first, last = int(bounds[0], 16), int(bounds[-1], 16)
        table[first:last + 1] = bytes([CLASSES.index(name)]) * (last + 1 - first)
    for span, prop in spans(directory, "emoji/emoji-data.txt"):
        if prop == "Extended_Pictographic":
            for cp in span:
                table[cp] |= 128

    pages = {}
    index = bytearray()
    for start in range(0, len(table), 256):
        page = bytes(table[start:start + 256])
        index += struct.pack("<H", pages.setdefault(page, len(pages)))
    return index + b"".join(pages)


def segments(directory, name):
    result = bytearray()
    count = 0
    for line in cases(directory, f"auxiliary/{name}BreakTest.txt"):
        text = bytearray()
        points = []
        scalars = 0
        for token in line.split():
            if token == "÷":
                points.append((scalars, len(text)))
            elif token != "×":
                text.extend(chr(int(token, 16)).encode())
                scalars += 1
        result += struct.pack("<HH", len(text), len(points))
        result += text
        for scalar, offset in points:
            result += struct.pack("<HH", scalar, offset)
        count += 1
    print(name, count, "rows,", len(result), "bytes")
    return result


def normalization(directory):
    result = bytearray()
    listed = set()
    section = None
    count = 0
    for line in cases(directory, "NormalizationTest.txt"):
        if line.startswith("@Part"):
            section = line
            continue
        columns = line.split(";")[:5]
        for i, column in enumerate(columns):
            text = "".join(chr(int(cp, 16)) for cp in column.split())
            if section == "@Part1" and i == 0:
                listed.add(ord(text))
            data = text.encode()
            result += struct.pack("<H", len(data)) + data
        count += 1
    # Part 1 also assigns an identity mapping to all other assigned scalars.
    ranges = bytearray()
    start = None
    other = 0
    for cp, category in enumerate(categories(directory)):
        if category not in {"Cn", "Cs"} and cp not in listed:
            other += 1
            if start is None:
                start = cp
        elif start is not None:
            ranges += struct.pack("<II", start, cp)
            start = None
    assert start is None
    print("Normalization", count, "rows,", len(result), "bytes;", other, "identity scalars")
    # u32 row count, five UTF-8 strings per row (u16 byte length), then u32 range pairs.
    return struct.pack("<I", count) + result + ranges


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("ucd", type=Path)
    parser.add_argument("--normalization", type=Path, help="also write the standalone NFC corpus")
    args = parser.parse_args()
    source = args.ucd
    target = CONE / "tests"
    table = properties(source)
    words = segments(source, "Word")
    graphemes = segments(source, "Grapheme")
    (CONE / "src/word-properties.bin").write_bytes(table)
    (target / "audit-grapheme.bin").write_bytes(graphemes)
    (target / "audit-word.bin").write_bytes(words)
    if args.normalization:
        args.normalization.write_bytes(normalization(source))
