"""Generate the pinned Unicode 18.0.0 UAX #14 table and scalar conformance cases.

Run python3 scripts/line_break.py /path/to/extracted/ucd, keeping the UCD directory
layout from https://www.unicode.org/Public/18.0.0/ucd/. Terms in
src/scoop.text/UNICODE-LICENSE.txt. No network access during a build.
"""
from hashlib import sha256
from pathlib import Path
import struct
import sys

CONE = Path(__file__).resolve().parents[1] / "src/scoop.text"
SHA = {
    "LineBreak.txt": "ae8cf1970c73f3f1a12d77852df96c4b2b1723ca8b388e36bb5739250c6849de",
    "UnicodeData.txt": "0736451de439ae7baf1425136617da495e09ee5afbe6e394374db7009ea08950",
    "EastAsianWidth.txt": "a0cf29eacd00cfcaec4381c6b7c281685f18dbb4e7ff82b4076ccb342ca839aa",
    "emoji/emoji-data.txt": "80d00f8e616a0ef27fd6b8de3b758c06383b5d917e2977709578e68baf733bf1",
    "auxiliary/LineBreakTest.txt": "fd9ff9eca411080085b41471bba79ae19d9db2e16924f9770b8509f1affd3f95",
}
# Resolved LB1 values in the same order as lineClasses in line.scoop.
CLASSES = (
    "AL AK AP AS B2 BA BB BK CB CL CM CP CR EB EM EX GL H2 H3 HH HL HY ID "
    "IN IS JL JT JV LF NL NS NU OP PO PR QU RI SP SY VF VI WJ ZW ZWJ"
).split()
EAST, INITIAL, FINAL, CIRCLE, RESERVED_EMOJI = 1, 2, 4, 8, 16


def lines(directory, name):
    raw = (directory / name).read_bytes()
    if sha256(raw).hexdigest() != SHA[name]:
        raise ValueError(f"Expected Unicode 18.0.0 {name}")
    for line in raw.decode().splitlines():
        data = line.partition("#")[0].strip()
        if data:
            yield data


def spans(directory, name):
    for line in lines(directory, name):
        spec, value = map(str.strip, line.split(";"))
        bounds = spec.split("..")
        yield range(int(bounds[0], 16), int(bounds[-1], 16) + 1), value


def categories(directory):
    result = ["Cn"] * 0x110000
    first = None
    for line in lines(directory, "UnicodeData.txt"):
        cp, name, category = line.split(";")[:3]
        index = int(cp, 16)
        if name.endswith(", First>"):
            first = index
        elif name.endswith(", Last>"):
            if first is None:
                raise ValueError("Unpaired range end")
            result[first:index + 1] = [category] * (index + 1 - first)
            first = None
        else:
            result[index] = category
    return result


def properties(directory):
    category = categories(directory)
    # LB1 maps the UCD default XX to AL (number zero). The UCD lists ranges
    # whose unassigned points have more specific defaults explicitly.
    classes = bytearray(len(category))
    flags = bytearray(len(category))
    for span, name in spans(directory, "LineBreak.txt"):
        for cp in span:
            if name == "SA":
                resolved = "CM" if category[cp] in {"Mn", "Mc"} else "AL"
            elif name in {"AI", "SG", "XX"}:
                resolved = "AL"
            else:
                resolved = "NS" if name == "CJ" else name
            classes[cp] = CLASSES.index(resolved)
            if category[cp] == "Pi":
                flags[cp] |= INITIAL
            if category[cp] == "Pf":
                flags[cp] |= FINAL
    flags[0x25CC] |= CIRCLE
    for span, width in spans(directory, "EastAsianWidth.txt"):
        if width in {"F", "W", "H"}:
            for cp in span:
                flags[cp] |= EAST
    for span, value in spans(directory, "emoji/emoji-data.txt"):
        if value == "Extended_Pictographic":
            for cp in span:
                if category[cp] == "Cn":
                    flags[cp] |= RESERVED_EMOJI

    # Interleaved class and flags. A little-endian 16-bit id selects each 256-scalar page.
    ids = {}
    index = bytearray()
    for start in range(0, len(classes), 256):
        page = bytearray(512)
        page[::2] = classes[start:start + 256]
        page[1::2] = flags[start:start + 256]
        index += struct.pack("<H", ids.setdefault(bytes(page), len(ids)))
    return index + b"".join(ids)


def examples(directory):
    result = bytearray()
    for line in lines(directory, "auxiliary/LineBreakTest.txt"):
        text = bytearray()
        boundaries = []
        for token in line.split():
            if token == "÷":
                boundaries.append(len(text))
            elif token != "×":
                text.extend(chr(int(token, 16)).encode())
        result += struct.pack("<HH", len(text), len(boundaries))
        result += text
        result += struct.pack(f"<{len(boundaries)}H", *boundaries)
    return result


if __name__ == "__main__":
    source = Path(sys.argv[1])
    table, cases = properties(source), examples(source)
    (CONE / "src/line-properties.bin").write_bytes(table)
    (CONE / "tests/line-cases.bin").write_bytes(cases)
