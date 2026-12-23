"""Generate script tags from Unicode 18 Scripts and PropertyValueAliases."""
from hashlib import sha256
from pathlib import Path
from struct import pack
import sys

SHA = {
    "Scripts": "0071fd81b6aeae25f6e8bce8efec3066a6476a91b49bdb2f52dc76e817862a6a",
    "PropertyValueAliases": "06c4c8eaf7b0bf34abe73b113da1215bd784ac254d4c223600b90267caa4bbbd",
}


def records(folder, name):
    data = (folder / (name + ".txt")).read_bytes()
    if sha256(data).hexdigest() != SHA[name]:
        raise ValueError(f"Expected Unicode 18.0.0 {name}")
    for line in data.decode().splitlines():
        record = line.partition("#")[0].strip()
        if record:
            yield list(map(str.strip, record.split(";")))


def table(folder):
    names = {entry[2]: entry[1] for entry in records(folder, "PropertyValueAliases")
             if entry[0] == "sc"}
    ranges = []
    for span, name in records(folder, "Scripts"):
        interval = span.split("..")
        ranges.append((int(interval[0], 16), int(interval[-1], 16), names[name]))
    merged = []
    for lo, hi, tag in sorted(ranges):
        if merged and merged[-1][1] + 1 == lo and merged[-1][2] == tag:
            merged[-1] = merged[-1][0], hi, tag
        else:
            merged.append((lo, hi, tag))
    return b"".join(pack(">II4s", lo, hi, tag.encode("ascii")) for lo, hi, tag in merged)


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "src/scoop.text/src/script-tags.bin"
    out.write_bytes(table(Path(sys.argv[1])))
