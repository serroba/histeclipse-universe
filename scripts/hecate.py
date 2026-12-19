"""Extract the local HECATEv2 context. See hecate.md for provenance and the exact TSV query."""

import argparse
import hashlib
import json
from pathlib import Path

URL = (
    "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv?"
    "-source=J/MNRAS/548/G522/hecatev2&-out=PGC,RAJ2000,DEJ2000,Dist&-out.max=unlimited&-sort=PGC"
)
# A VizieR response includes the current time. Pin its data records, independent of order.
SHA256 = "0778edd13b3a4567947c37101828b199cb1802a0f41fa447bafcb20c1b8339cc"
# The named galaxies in the map's neighbours.ts, matched to HECATEv2 by J2000 position.
LANDMARKS = {
    17223, 3085, 2557, 2555, 2429, 5818,  # LMC, SMC, M31, M32, M110, M33
    2789, 28630, 46957, 47404, 42407, 41361, 45657, 44715,  # NGC 253 through NGC 4889
}


def records(path):
    lines = path.read_bytes().splitlines()
    header = b"PGC\tRAJ2000\tDEJ2000\tDist"
    if header not in lines:
        raise ValueError("Expected HECATEv2 columns PGC, RAJ2000, DEJ2000, Dist")
    rows = sorted(line.strip() for line in lines[lines.index(header) + 3:] if line.strip())
    if hashlib.sha256(b"\n".join(rows) + b"\n").hexdigest() != SHA256:
        raise ValueError("Expected the exact HECATEv2 catalogue from VizieR")
    for line in rows:
        pgc, ra, dec, dist = line.split(b"\t")
        yield int(pgc), float(ra), float(dec), float(dist)


def sample(rows, limit=4096):
    """Keep every eligible galaxy within 10 Mpc, then sample the rest by stable PGC hash."""
    candidates = []
    for pgc, ra, dec, dist in rows:
        if pgc in LANDMARKS or not 1 <= dist < 44:
            continue
        rank = hashlib.sha256(str(pgc).encode("ascii")).digest()
        candidates.append((dist >= 10, rank, pgc, ra, dec, dist))
    selected = sorted(candidates)[:limit]
    # Interleave the near and far samples using a separate ordering for progressive display.
    selected.sort(key=lambda item: hashlib.sha256(item[1]).digest())
    positions = [
        [round(ra, 4) % 360, round(dec, 4), round(dist, 4)]
        for _, _, _, ra, dec, dist in selected
    ]
    return {"total": len(candidates), "rows": positions}


def build(path: Path):
    return sample(records(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path, help=URL)
    args = parser.parse_args()
    print(json.dumps(build(args.catalogue), separators=(",", ":"), allow_nan=False))
