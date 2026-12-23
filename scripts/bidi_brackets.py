"""Rebuild the paired bracket index from Unicode 18 BidiBrackets.txt."""
import hashlib
from pathlib import Path
import struct
import sys

EXPECTED = "4b3b62e4a14b84ee752808c810c602534921c09a4a1bf78cfbee566d66c125b3"


def table(raw):
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("Expected Unicode 18.0.0 BidiBrackets.txt")
    pairs = {}
    for line in raw.decode().splitlines():
        values = line.partition("#")[0].strip()
        if values:
            code, match, kind = map(str.strip, values.split(";"))
            pairs[int(code, 16)] = int(match, 16), kind
    result = bytearray()
    for code, (match, kind) in sorted(pairs.items()):
        if kind not in {"o", "c"} or pairs[match][0] != code:
            raise ValueError("invalid bracket pair")
        # Both variants of the canonical U+2329 / U+3008 pair share one identifier.
        opening = code if kind == "o" else match
        result += struct.pack("<HHB", code, 0x3008 if opening == 0x2329 else opening, kind == "o")
    return result


if __name__ == "__main__":
    dst = Path(__file__).resolve().parents[1] / "src/scoop.text/src/bidi/brackets.bin"
    dst.write_bytes(table(Path(sys.argv[1]).read_bytes()))
