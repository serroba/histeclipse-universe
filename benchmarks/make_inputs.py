"""Prepare matched samples outside of docs. No data files are fetched."""

import csv
import gzip
import json
import math
import struct
import sys
from pathlib import Path

import duckdb


def check(source, recovered):
    # Compare binary64 values, including the sign of zero. IDs must retain every digit.
    for (key, *values), (other, *floats) in zip(source, recovered, strict=True):
        if key != str(other) or struct.pack(">ddd", *values) != struct.pack(">ddd", *floats):
            raise ValueError(f"Round trip failed for target {key}")


def main(csv_file, out):
    with csv_file.open(newline="", encoding="utf-8") as source:
        rows = [
            [row["id"], float(row["ra"]), float(row["dec"]), float(row["z"])]
            for row in csv.DictReader(source)
        ]
    if not rows or any(not all(map(math.isfinite, row[1:])) for row in rows):
        raise ValueError("Expected at least one row and finite measurements")

    out.mkdir(parents=True, exist_ok=True)
    data = json.dumps(rows, separators=(",", ":")).encode()
    packed = gzip.compress(data, compresslevel=9, mtime=0)
    (out / "sky.json.gz").write_bytes(packed)
    check(rows, json.loads(gzip.decompress(packed)))

    path = out / "sky.parquet"
    with duckdb.connect(config={"threads": 1}) as db:
        db.execute("CREATE TABLE sky (id BIGINT, ra DOUBLE, dec DOUBLE, z DOUBLE)")
        db.executemany("INSERT INTO sky VALUES (?, ?, ?, ?)", rows)
        db.execute("COPY sky TO ? (FORMAT PARQUET, COMPRESSION ZSTD, COMPRESSION_LEVEL 9)", [str(path)])
        check(rows, db.execute("SELECT id,ra,dec,z FROM read_parquet(?)", [str(path)]).fetchall())
    print(f"{len(rows)} exact round trips, DuckDB {duckdb.__version__}")
    print(f"JSON {len(data)} B, gzip {len(packed)} B, Parquet {path.stat().st_size} B")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
