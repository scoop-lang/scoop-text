"""Generate Unicode vertical orientation ranges from the pinned UCD input."""

import hashlib
from pathlib import Path
import sys

# https://www.unicode.org/Public/18.0.0/ucd/VerticalOrientation.txt
SHA = "0803e09669d7aa7137de678e55b848bd418c6632694fa1b05f0b40941103c748"


def generate(filename):
    raw = Path(filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("Expected Unicode VerticalOrientation 18.0.0")
    ranges = []
    for line in raw.decode().splitlines():
        data = line.partition("#")[0].strip()
        if not data:
            continue
        interval, value = map(str.strip, data.split(";"))
        # R is the default. U and Tu both use upright fallback with vertical shaping.
        if value == "R":
            continue
        fields = interval.split("..")
        lo, hi = int(fields[0], 16), int(fields[-1], 16)
        code = {"U": 1, "Tu": 1, "Tr": 2}[value]
        if ranges and ranges[-1][1] + 1 == lo and ranges[-1][2] == code:
            ranges[-1] = (ranges[-1][0], hi, code)
        else:
            ranges.append((lo, hi, code))
    print("package scoop.text.layout.skia\n")
    print("// Unicode 18.0.0 · see UNICODE-LICENSE.txt and scripts/vertical_orientation.py")
    print("// Closed intervals, followed by the orientation code. Gaps default to R.")
    print("internal val orientationRanges: Array<Int> = [")
    for i, (lo, hi, code) in enumerate(ranges):
        suffix = "," if i + 1 < len(ranges) else ""
        print(f"    0x{lo:x},\n    0x{hi:x},\n    {code}{suffix}")
    print("]")


if __name__ == "__main__":
    generate(sys.argv[1])
