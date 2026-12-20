"""Build 1.3.0: every DESI DR1 clustering target in five evenly thinned levels of sky tiles.

Each target gets a fixed rank from the SHA-256 of its TARGETID. Level 0 keeps ranks below 1/256
of the range, level 1 the next ones below 1/64, then 1/16, 1/4 and the rest, so every level is a
uniform thinning of the full catalogue: the same fraction of DESI everywhere, never a denser
strip. Level L is cut into an octree of depth L over right ascension, sin(declination) and
ln(redshift), so a viewer fetches finer levels only for the cells it is close to.

A tile is little-endian unsigned 16-bit triples (RA, sin Dec, ln z), quantised over the ranges in
ENCODING, grouped by tracer in KINDS order. The index for each level lists its tiles with the
count for each tracer and the tile's SHA-256; the release manifest pins the indexes.
"""

import argparse
import hashlib
import json
from math import log, radians, sin
from pathlib import Path
import struct

from scripts import context, desi

VERSION = "1.3.0"
RELEASE = desi.RELEASE.parent / VERSION
BASE = desi.RELEASE.parent / "1.2.0"
KINDS = ("BGS_BRIGHT", "LRG", "ELG_LOPnotqso", "QSO")
CHECKSUMS = {
    **context.CHECKSUMS,
    "ELG_LOPnotqso_NGC": "3c5cf1bc18867d63d11390ad7a375fa84ddeaa7323d75bb573fe999dba1221d5",
    "ELG_LOPnotqso_SGC": "0314f6ffb8a13e68b43dcfaf96c23fd5f8cfac611977cd6a87aae9f2d87a1c9f",
}
# Row widths and the four columns we read. Each binary table starts at byte 8640.
LAYOUTS = {
    "BGS_BRIGHT": (117, struct.Struct(">qd8xdd")),
    "LRG": (97, struct.Struct(">qd8xdd")),
    "ELG_LOPnotqso": (113, struct.Struct(">qd8xdd")),
    "QSO": (105, struct.Struct(">q8xddxd")),
}
# Level L keeps ranks below 2**64 / DIVISORS[L] not taken by a coarser level.
DIVISORS = (256, 64, 16, 4, 1)
Z_MIN, Z_MAX = 0.01, 3.5
ENCODING = {"ra": [0, 360], "sinDec": [-1, 1], "lnZ": [log(Z_MIN), log(Z_MAX)]}
STEPS = 65535
POINT = struct.Struct("<HHH")


def records(data, catalogue):
    """TARGETID, Z, RA and DEC from verified FITS bytes."""
    tracer, _ = catalogue.rsplit("_", 1)
    width, columns = LAYOUTS[tracer]
    if hashlib.sha256(data).hexdigest() != CHECKSUMS[catalogue]:
        raise ValueError(f"Expected DESI DR1 v1.5 {catalogue}_clustering.dat.fits")
    if data[3200:3208] != b"NAXIS2  " or int(data[3130:3150]) != width:
        raise ValueError("Unexpected FITS table layout")
    count = int(data[3210:3230])
    for offset in range(8640, 8640 + count * width, width):
        row = columns.unpack_from(data, offset)
        if tracer == "QSO":
            target, ra, dec, z = row
            yield target, z, ra, dec
        else:
            yield row


def level(target):
    rank = int.from_bytes(hashlib.sha256(str(target).encode("ascii")).digest()[:8], "big")
    for index, divisor in enumerate(DIVISORS):
        if rank < 2**64 // divisor:
            return index
    raise AssertionError("unreachable")


def quantise(value, low, high):
    return min(STEPS, max(0, round((value - low) / (high - low) * STEPS)))


def encode(ra, dec, z):
    return (
        quantise(ra, 0, 360),
        quantise(sin(radians(dec)), -1, 1),
        quantise(log(z), log(Z_MIN), log(Z_MAX)),
    )


def cell(point, depth):
    a, b, c = (value >> (16 - depth) for value in point)
    return (a << (2 * depth)) | (b << depth) | c


def tile(rows):
    """rows: (kind index, TARGETID, z, ra, dec), coarse tracers first. The first wins a repeat."""
    seen = set()
    tiles = [{} for _ in DIVISORS]
    totals = [[0] * len(KINDS) for _ in DIVISORS]
    for kind, target, z, ra, dec in rows:
        if target in seen or not Z_MIN <= z <= Z_MAX:
            continue
        seen.add(target)
        point = encode(ra, dec, z)
        depth = level(target)
        groups = tiles[depth].setdefault(cell(point, depth), [bytearray() for _ in KINDS])
        groups[kind] += POINT.pack(*point)
        totals[depth][kind] += 1
    return tiles, totals


def release(tiles, totals):
    """Index and tile bytes for every level, keyed by path within the release."""
    files = {}
    for depth, cells in enumerate(tiles):
        chunks = []
        for key in sorted(cells):
            body = b"".join(cells[key])
            files[f"tiles/{depth}/{key}.bin"] = body
            counts = [len(group) // POINT.size for group in cells[key]]
            chunks.append([key, *counts, hashlib.sha256(body).hexdigest()])
        files[f"tiles-{depth}.json"] = desi.encode({
            "schemaVersion": 1,
            "sources": ["desiDR1"],
            "level": depth,
            "divisor": DIVISORS[depth],
            "kinds": list(KINDS),
            "encoding": ENCODING,
            "totals": totals[depth],
            "chunks": chunks,
        })
    return files


def build(files):
    """Carry 1.2.0 byte-for-byte and add the tile indexes to its manifest."""
    manifest = json.loads((BASE / "manifest.json").read_bytes())
    out = {}
    for entry in manifest["datasets"]:
        body = (BASE / entry["file"]).read_bytes()
        if hashlib.sha256(body).hexdigest() != entry["sha256"]:
            raise ValueError(f"Corrupt base dataset: {entry['file']}")
        out[entry["file"]] = body
    manifest["release"] = VERSION
    for depth in range(len(DIVISORS)):
        name = f"tiles-{depth}.json"
        manifest["datasets"].append({
            "id": f"tiles-{depth}", "file": name, "bytes": len(files[name]),
            "sha256": hashlib.sha256(files[name]).hexdigest(),
        })
    out.update(files)
    out["manifest.json"] = desi.encode(manifest)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for kind in KINDS:
        option = "--" + kind.split("_")[0].lower()
        parser.add_argument(option, type=Path, nargs=2, required=True, metavar=("NORTH", "SOUTH"))
    parser.add_argument("--build", action="store_true", help="Write a new immutable release")
    args = parser.parse_args()

    def rows():
        for kind, name in enumerate(KINDS):
            paths = getattr(args, name.split("_")[0].lower())
            for cap, path in zip(("NGC", "SGC"), paths, strict=True):
                # Paths may be pipes streamed from the archive, so read them whole.
                for target, z, ra, dec in records(path.read_bytes(), f"{name}_{cap}"):
                    yield kind, target, z, ra, dec

    tiles, totals = tile(rows())
    files = build(release(tiles, totals))
    if args.build:
        RELEASE.mkdir()
        for name, body in files.items():
            (RELEASE / name).parent.mkdir(parents=True, exist_ok=True)
            (RELEASE / name).write_bytes(body)
    for name, body in files.items():
        if (RELEASE / name).read_bytes() != body:
            raise SystemExit(f"Release differs at {name}")
    for depth, counts in enumerate(totals):
        print("Level", depth, "keeps", dict(zip(KINDS, counts)), "in", len(tiles[depth]), "tiles")
    print("Tiles", sum(len(b) for n, b in files.items() if n.startswith("tiles/")), "bytes")
    print("Manifest SHA-256", hashlib.sha256(files["manifest.json"]).hexdigest())


if __name__ == "__main__":
    main()
