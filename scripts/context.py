"""Build 1.2.0 from HECATEv2, three DESI tracers and the unchanged 1.1.0 datasets."""

import argparse
from bisect import bisect_right
import hashlib
import heapq
import json
import mmap
from pathlib import Path
import struct

from scripts import desi, hecate

VERSION = "1.2.0"
RELEASE = desi.RELEASE.parent / VERSION
# DESI DR1 LSS iron v1.5, dr1_survey_catalogs_dr1_LSS_iron_LSScats_v1.5.sha256sum
CHECKSUMS = {
    "BGS_BRIGHT_NGC": "04b86400761459a30592d52e86cb56cdd9457c1a6a3b8a310e31f517e9dfc5b1",
    "BGS_BRIGHT_SGC": "1a411153ebb6f492f45d55ac7347fc702665994c8fd94ffe71f29a160c3fe053",
    "LRG_NGC": "84548c4ea5208232f1c2f04416ddf272c72fa31313e3bbb60e67d134f186a027",
    "LRG_SGC": "ae478557d9ef70257cc689197052515f5ebbc0b23359c81159a8ad3289332e69",
    "QSO_NGC": "9d01efdc6dc3c2a403369e5a8e0f7129a8ff08b5e503d9b0c6b91b7bc589f784",
    "QSO_SGC": "875c67fe9ef5c03c1daf9fe5606f254b3ab6e91c4fb01ef304f6fa9a7a2c1bc4",
}
# Each binary table starts at byte 8640. BGS and LRG store TARGETID, Z, NTILE, RA, DEC.
# In the QSO files the first six columns are TARGETID, NTILE, RA, DEC, PHOTSYS, Z.
LAYOUTS = {
    "BGS_BRIGHT": struct.Struct(">qd8xdd77x"),
    "LRG": struct.Struct(">qd8xdd57x"),
    "QSO": struct.Struct(">q8xddxd64x"),
}
EDGES = (0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.4)
LIMITS = (1024, 2048, 2048, 2560, 2560, 2048)


def records(path, catalogue):
    """Read verified FITS binaries, yielding TARGETID, Z, RA and DEC for all three tracers."""
    tracer, _ = catalogue.rsplit("_", 1)
    layout = LAYOUTS[tracer]
    with path.open("rb") as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if hashlib.sha256(data).hexdigest() != CHECKSUMS[catalogue]:
            raise ValueError(f"Expected DESI DR1 v1.5 {catalogue}_clustering.dat.fits")
        if data[3200:3208] != b"NAXIS2  " or int(data[3130:3150]) != layout.size:
            raise ValueError("Unexpected FITS table layout")
        count = int(data[3210:3230])
        for offset in range(8640, 8640 + count * layout.size, layout.size):
            row = layout.unpack_from(data, offset)
            if tracer == "QSO":
                target, ra, dec, z = row
                yield target, z, ra, dec
            else:
                yield row


def both_caps(tracer, paths):
    for cap, path in zip(("NGC", "SGC"), paths, strict=True):
        yield from records(path, f"{tracer}_{cap}")


def band(ra, dec, z):
    """Assign by unrounded redshift, leaving the existing survey strip to the detail tiles."""
    if not EDGES[0] <= z < EDGES[-1]:
        return None
    if z >= 0.1 and 130 <= ra < 230 and -5 <= dec < 5:
        return None
    return bisect_right(EDGES, z) - 1


def sample(rows, limits=LIMITS, classify=band, z_digits=6):
    """Keep the lowest hashes per band using bounded heaps, in either input order."""
    seen = set()
    groups = [[] for _ in limits]
    for target, z, ra, dec in rows:
        index = classify(ra, dec, z)
        if index is None or target in seen:
            continue
        seen.add(target)
        digest = hashlib.sha256(str(target).encode("ascii")).digest()
        item = (-int.from_bytes(digest, "big"), -target, ra, dec, z)
        if len(groups[index]) < limits[index]:
            heapq.heappush(groups[index], item)
        else:
            heapq.heappushpop(groups[index], item)
    positions = [
        [round(ra, 4), round(dec, 4), round(z, z_digits)]
        for group in groups
        for _, _, ra, dec, z in sorted(group, reverse=True)
    ]
    return {"total": len(seen), "rows": positions}


def deep_sample(lrg_rows, qso_rows):
    """One uniform hash sample per tracer. Preserve each population's relative depth counts."""
    def lrg(ra, dec, z):
        return 0 if 0.4 <= z < 0.8 else None

    def qso(ra, dec, z):
        return 0 if 0.8 <= z < 3.5 else None

    return {
        "schemaVersion": 1,
        "sources": ["desiDR1"],
        **sample(lrg_rows, (4096,), lrg, 5),
        "quasars": sample(qso_rows, (8192,), qso, 5),
    }


def build(context, deep):
    """Reuse the verified 1.1.0 datasets byte-for-byte alongside the context."""
    manifest = json.loads((desi.RELEASE / "manifest.json").read_bytes())
    files = {}
    for entry in manifest["datasets"]:
        name = entry["file"]
        files[name] = (desi.RELEASE / name).read_bytes()
        if hashlib.sha256(files[name]).hexdigest() != entry["sha256"]:
            raise ValueError(f"Corrupt base dataset: {name}")
    manifest["release"] = VERSION
    for name, data in (("context", context), ("deep", deep)):
        body = desi.encode(data)
        files[name + ".json"] = body
        manifest["datasets"].append({
            "id": name, "file": name + ".json", "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
        })
    files["manifest.json"] = desi.encode(manifest)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("north", type=Path)
    parser.add_argument("south", type=Path)
    parser.add_argument("local", type=Path, help="HECATEv2 VizieR TSV export, see hecate.md")
    for option in ("--lrg", "--qso"):
        parser.add_argument(option, type=Path, nargs=2, required=True, metavar=("NORTH", "SOUTH"))
    parser.add_argument("--build", action="store_true", help="Write a new immutable release")
    args = parser.parse_args()
    context = {
        "schemaVersion": 1,
        "sources": ["desiDR1", "hecateV2"],
        **sample(both_caps("BGS_BRIGHT", [args.north, args.south])),
        "local": hecate.build(args.local),
    }
    deep = deep_sample(both_caps("LRG", args.lrg), both_caps("QSO", args.qso))
    files = build(context, deep)
    if args.build:
        RELEASE.mkdir()
        for name, body in files.items():
            (RELEASE / name).write_bytes(body)
    for name, body in files.items():
        if (RELEASE / name).read_bytes() != body:
            raise SystemExit(f"Release differs at {name}")
    print("DESI", len(context["rows"]), "of", context["total"], "targets")
    print("HECATEv2", len(context["local"]["rows"]), "of", context["local"]["total"], "targets")
    print("LRG", len(deep["rows"]), "of", deep["total"], "targets")
    print("QSO", len(deep["quasars"]["rows"]), "of", deep["quasars"]["total"], "targets")
    print("Context", len(files["context.json"]), "bytes, deep", len(files["deep.json"]), "bytes")
    print("Manifest SHA-256", hashlib.sha256(files["manifest.json"]).hexdigest())


if __name__ == "__main__":
    main()
