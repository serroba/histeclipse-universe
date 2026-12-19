"""Extract the fixed DESI DR1 North Galactic Cap slice and reproduce our benchmark."""

import argparse
import csv
import hashlib
import json
from bisect import bisect_right
import struct
from pathlib import Path

URL = "https://data.desi.lbl.gov/public/dr1/survey/catalogs/dr1/LSS/iron/LSScats/v1.5/BGS_BRIGHT-21.5_NGC_clustering.dat.fits"
SHA256 = "b67e8e3ee579d9673089f2c9c6930b793a2bf1895f85198472fb7fc5aa392825"
OVERVIEW = 4096
VERSION = "1.1.0"
RELEASE = Path(__file__).resolve().parents[1] / "docs" / "releases" / VERSION


def rank(row):
    return hashlib.sha256(row[0].encode("ascii")).digest(), row[0]


def tile(ra, z):
    # Half-open intervals. Never floor a floating-point redshift difference.
    return int((ra - 130) // 20), bisect_right((0.2, 0.3), z)


def extract(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("Expected the exact DR1 v1.5 LSS BGS_BRIGHT-21.5 NGC clustering file")
    # Only this pinned FITS layout. LSS extension, 3 header blocks incl. primary.
    # TARGETID (K), Z (D), skip NTILE (K), RA and DEC (D). Ignore other columns.
    layout = struct.Struct(">qd8xdd77x")
    rows = []
    for identifier, z, ra, dec in layout.iter_unpack(memoryview(raw)[8640:8640 + 217614 * 117]):
        if 130 <= ra < 230 and -5 <= dec < 5 and 0.1 <= z < 0.4:
            rows.append([str(identifier), ra, dec, z])
    return sorted(rows, key=rank)


def parquet(rows, path):
    """Optional local pipeline cache. Never ship this copy to Pages."""
    import duckdb

    with duckdb.connect(config={"threads": 1}) as db:
        db.execute("CREATE TABLE sky (id BIGINT, ra DOUBLE, dec DOUBLE, z DOUBLE)")
        db.executemany("INSERT INTO sky VALUES (?, ?, ?, ?)", rows)
        db.execute("COPY sky TO ? (FORMAT PARQUET, COMPRESSION ZSTD, COMPRESSION_LEVEL 9)", [str(path)])
        restored = db.execute("SELECT id::VARCHAR, ra, dec, z FROM read_parquet(?)", [str(path)])
        result = sorted(map(list, restored.fetchall()), key=rank)
        if encode(result) != encode(rows):
            raise ValueError("Parquet round trip changed the sample")
        return result


def encode(obj):
    return (json.dumps(obj, separators=(",", ":"), allow_nan=False) + "\n").encode()


def build(rows):
    parts = {(s, d): [] for s in range(5) for d in range(3)}
    for row in rows:
        parts[tile(row[1], row[3])].append(row)
    header = {"schemaVersion": 1, "sources": ["desiDR1"]}
    # Keep the other two views working on the same pin, without changing older releases.
    files = {"landmarks.json": (RELEASE.parent / "1.0.1" / "landmarks.json").read_bytes()}
    tiles = []
    for (sky, depth), members in parts.items():
        name = f"sky-{sky}-{depth}"
        tiles.append({"id": name, "sky": sky, "depth": depth, "count": len(members)})
        files[name + ".json"] = encode({**header, "id": name, "rows": members})
    files["survey.json"] = encode({
        **header, "total": len(rows), "rows": rows[:OVERVIEW], "tiles": tiles
    })
    files["manifest.json"] = encode({
        "schemaVersion": 1, "source": "universe", "release": VERSION,
        "datasets": [{
            "id": name.removesuffix(".json"), "file": name, "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
        } for name, body in files.items()],
    })
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fits", type=Path, help=URL)
    parser.add_argument("--benchmark", type=Path, help="Write the fixed overview as CSV")
    parser.add_argument("--parquet", type=Path, help="Write and read a local DuckDB cache")
    parser.add_argument("--build", action="store_true", help="Create a new immutable release")
    args = parser.parse_args()
    rows = extract(args.fits)
    if args.benchmark:
        with args.benchmark.open("w", newline="", encoding="ascii") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["id", "ra", "dec", "z"])
            writer.writerows(rows[:OVERVIEW])
        if not args.build and not args.parquet:
            return
    if args.parquet:
        rows = parquet(rows, args.parquet)
    files = build(rows)
    if args.build:
        RELEASE.mkdir()
        for name, body in files.items():
            (RELEASE / name).write_bytes(body)
    for name, body in files.items():
        if (RELEASE / name).read_bytes() != body:
            raise SystemExit(f"Release differs at {name}")
    print(len(rows), "galaxies,", len(files), "files,", sum(map(len, files.values())), "bytes")
    print("Manifest SHA-256", hashlib.sha256(files["manifest.json"]).hexdigest())


if __name__ == "__main__":
    main()
