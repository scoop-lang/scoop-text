"""Encode Unicode 18 UAX #9 conformance cases for examples/bidi.

Usage: python3 scripts/bidi_cases.py <ucd directory> <output.bin>
"""
from hashlib import sha256
from pathlib import Path
from struct import pack
import sys

DIGESTS = {
    "BidiCharacterTest.txt": "045b24d2c8ab066951bd32fe8c6b4de34647f72b5b1c7df0265f24ab53573e01",
    "BidiTest.txt": "9af2f882a4ab50912e388f069a673b94eacd82fa6d07d20a3ff7f3c759e905aa",
}

# One non-bracket representative per class. Do not introduce a bracket into ON cases.
SAMPLE = dict(zip(
    "L R AL EN ES ET AN CS NSM BN B S WS ON LRE LRO RLE RLO PDF LRI RLI FSI PDI".split(),
    "aאا1+$١,\u0300\u00ad\n\t *\u202a\u202d\u202b\u202e\u202c\u2066\u2067\u2068\u2069",
    strict=True,
))


def fields(path):
    data = path.read_bytes()
    if sha256(data).hexdigest() != DIGESTS[path.name]:
        raise ValueError(f"Expected Unicode 18.0.0 {path.name}")
    for n, raw in enumerate(data.decode().splitlines(), 1):
        line = raw.partition("#")[0].strip()
        if line:
            yield n, line


def write_case(out, row, mode, base, text, levels, order):
    data = text.encode()
    if len(text) != len(levels):
        raise ValueError(f"bad input at {row}")
    out.write(pack("<iBBHHH", row, mode, base, len(data), len(levels), len(order)))
    out.write(data)
    out.write(bytes(255 if x == "x" else int(x) for x in levels))
    out.write(pack(f"<{len(order)}H", *map(int, order)))


def encode(folder, out):
    for row, line in fields(folder / "BidiCharacterTest.txt"):
        codes, mode, base, levels, order = line.split(";")
        text = "".join(chr(int(ch, 16)) for ch in codes.split())
        write_case(out, row, int(mode), int(base), text, levels.split(), order.split())
    for row, line in fields(folder / "BidiTest.txt"):
        if line.startswith("@Levels:"):
            levels = line.partition(":")[2].split()
        elif line.startswith("@Reorder:"):
            order = line.partition(":")[2].split()
        elif not line.startswith("@"):
            names, choices = line.split(";")
            text = "".join(SAMPLE[name] for name in names.split())
            for bit, mode in ((1, 2), (2, 0), (4, 1)):
                if int(choices, 16) & bit:
                    write_case(out, -row, mode, 255, text, levels, order)


if __name__ == "__main__":
    with Path(sys.argv[2]).open("wb") as target:
        encode(Path(sys.argv[1]), target)
