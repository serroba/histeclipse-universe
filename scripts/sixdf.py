"""Build 1.5.0: the 6dF Galaxy Survey's southern redshifts as a second set of sky tiles.

DESI DR1 hardly reaches the southern sky. The 6dF Galaxy Survey (Jones et al. 2004, 2009) measured
redshifts over the whole southern sky away from the Milky Way's plane (|b| > 10°). Its final
catalogue, DR3, lists 124,646 galaxies: 6dFGS's own redshifts of quality 3 or 4, else one from
SDSS, 2dFGRS or ZCAT.

Kept here: every entry with a reliable redshift (quality 3 or 4, or 9 for SDSS and ZCAT), not a
Galactic source (quality 6), between z 0.01 and 3.5 like the DESI tiles. A galaxy DESI also
measured stays DESI's: a 6dFGS entry within 5 arcseconds and 0.002 in redshift of a DESI
BGS_BRIGHT target is left out, so the two surveys never draw one galaxy twice.

The tiles are built exactly as the DESI ones (``tiles``): the same five levels, thinned by a fixed
hash of the 6dFGS TARGETID, the same octree cells and point encoding, under ``south/``, with their
own indexes ``south-0.json``...``south-4.json``.

1.5.0 carries every dataset of 1.4.0 byte for byte but the DESI tile indexes. Those are rewritten
with one field added, ``release``: the release whose ``tiles/`` folder holds their files, 1.3.0,
whose bytes they pin by SHA-256. The DESI tiles are not copied again (61 MB a release).
"""

import argparse
import gzip
import hashlib
import json
from math import cos, floor, radians
from pathlib import Path

from scripts import desi, tiles

VERSION = "1.5.0"
RELEASES = desi.RELEASE.parent
RELEASE = RELEASES / VERSION
BASE = RELEASES / "1.4.0"
# The first release to publish the DESI tile files, which later releases point to.
TILE_HOME = "1.3.0"
CHECKSUM = "5e39581cd4aa1e700fe69526f60b0309b0eb8bed47088f713fabd2518897b612"
KINDS = ("6dFGS",)
QUALITIES = {3, 4, 9}
LIGHT_KM_S = 299792.458
MATCH_ARCSEC = 5
MATCH_Z = 0.002


def records(data):
    """TARGETID, z, RA and Dec of every reliable redshift in verified 6dFGSzDR3.txt.gz bytes."""
    if hashlib.sha256(data).hexdigest() != CHECKSUM:
        raise ValueError("Expected 6dFGSzDR3.txt.gz of 2009-03-13")
    return parse(gzip.decompress(data).decode("ascii"))


def parse(text):
    """As ``records``, from the catalogue's text."""
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        cols = line.split()
        if len(cols) != 26:
            raise ValueError(f"Unexpected 6dFGS row: {line[:40]}")
        if int(cols[17]) not in QUALITIES:
            continue
        hours, minutes, seconds = (float(value) for value in cols[1:4])
        sign = -1 if cols[4].startswith("-") else 1
        degrees, arcmin, arcsec = abs(float(cols[4])), float(cols[5]), float(cols[6])
        ra = 15 * (hours + minutes / 60 + seconds / 3600)
        dec = sign * (degrees + arcmin / 60 + arcsec / 3600)
        yield int(cols[22]), float(cols[14]) / LIGHT_KM_S, ra, dec


class Grid:
    """DESI targets in cells a little larger than the matching radius, to find a near one fast."""

    SIDE = 2 * MATCH_ARCSEC / 3600

    def __init__(self, rows):
        self.cells = {}
        for z, ra, dec in rows:
            self.cells.setdefault(self.key(ra, dec), []).append((z, ra, dec))

    def key(self, ra, dec):
        return floor(dec / self.SIDE), floor(ra * cos(radians(dec)) / self.SIDE)

    def near(self, z, ra, dec):
        """Whether a DESI target lies within the radius and redshift tolerance."""
        limit = (MATCH_ARCSEC / 3600) ** 2
        # Right ascension wraps at 0h: look on the far side of it too.
        cells = {self.key(ra + turn, dec) for turn in (-360, 0, 360)}
        for row, col in cells:
            for a in (row - 1, row, row + 1):
                for b in (col - 1, col, col + 1):
                    for other_z, other_ra, other_dec in self.cells.get((a, b), ()):
                        d_ra = ((ra - other_ra + 180) % 360 - 180) * cos(radians(dec))
                        close = d_ra * d_ra + (dec - other_dec) ** 2 <= limit
                        if close and abs(z - other_z) <= MATCH_Z:
                            return True
        return False


def rows(sixdf, grid):
    """Rows for ``tiles.tile``-style tiling, and how many entries DESI already had."""
    kept, matched = [], 0
    for target, z, ra, dec in sixdf:
        if grid.near(z, ra, dec):
            matched += 1
            continue
        kept.append((0, f"6dFGS:{target}", z, ra, dec))
    return kept, matched


def tile(entries):
    """As ``tiles.tile``, with a single kind; ``target`` is a string, hashed as it is."""
    tiles_ = [{} for _ in tiles.DIVISORS]
    totals = [[0] for _ in tiles.DIVISORS]
    seen = set()
    for kind, target, z, ra, dec in entries:
        if target in seen or not tiles.Z_MIN <= z <= tiles.Z_MAX:
            continue
        seen.add(target)
        point = tiles.encode(ra, dec, z)
        depth = tiles.level(target)
        tiles_[depth].setdefault(tiles.cell(point, depth), [bytearray()])[kind] += tiles.POINT.pack(*point)
        totals[depth][kind] += 1
    return tiles_, totals


def south(cells, totals):
    """Index and tile bytes for every level, keyed by path within the release."""
    files = {}
    for depth, level in enumerate(cells):
        chunks = []
        for key in sorted(level):
            body = b"".join(level[key])
            files[f"south/{depth}/{key}.bin"] = body
            chunks.append([key, len(body) // tiles.POINT.size, hashlib.sha256(body).hexdigest()])
        files[f"south-{depth}.json"] = desi.encode({
            "schemaVersion": 1,
            "sources": ["sixdfgsDR3"],
            "level": depth,
            "divisor": tiles.DIVISORS[depth],
            "kinds": list(KINDS),
            "encoding": tiles.ENCODING,
            "totals": totals[depth],
            "chunks": chunks,
        })
    return files


def build(files):
    """Carry 1.4.0's datasets, point its DESI tile indexes at 1.3.0, and add the south tiles."""
    manifest = json.loads((BASE / "manifest.json").read_bytes())
    out = {}
    for entry in manifest["datasets"]:
        body = (BASE / entry["file"]).read_bytes()
        if hashlib.sha256(body).hexdigest() != entry["sha256"]:
            raise ValueError(f"Corrupt base dataset: {entry['file']}")
        if entry["id"].startswith("tiles-"):
            index = json.loads(body)
            if (RELEASES / TILE_HOME / f"tiles-{index['level']}.json").read_bytes() != body:
                raise ValueError(f"{entry['file']} differs from {TILE_HOME}'s")
            body = desi.encode({**index, "release": TILE_HOME})
            entry.update(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
        out[entry["file"]] = body
    manifest["release"] = VERSION
    for depth in range(len(tiles.DIVISORS)):
        name = f"south-{depth}.json"
        manifest["datasets"].append({
            "id": f"south-{depth}", "file": name, "bytes": len(files[name]),
            "sha256": hashlib.sha256(files[name]).hexdigest(),
        })
    out.update(files)
    out["manifest.json"] = desi.encode(manifest)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sixdf", type=Path, required=True, metavar="6dFGSzDR3.txt.gz")
    parser.add_argument("--bgs", type=Path, nargs=2, required=True, metavar=("NORTH", "SOUTH"),
                        help="DESI DR1 BGS_BRIGHT clustering catalogues, to leave out repeats")
    parser.add_argument("--build", action="store_true", help="Write a new immutable release")
    args = parser.parse_args()

    def desi_rows():
        for cap, path in zip(("NGC", "SGC"), args.bgs, strict=True):
            # Paths may be pipes streamed from the archive, so read them whole.
            for _, z, ra, dec in tiles.records(path.read_bytes(), f"BGS_BRIGHT_{cap}"):
                # 6dFGS stops at declination +2° and z of about 0.2.
                if dec < 3 and z < 0.3:
                    yield z, ra, dec

    sixdf = list(records(args.sixdf.read_bytes()))
    kept, matched = rows(sixdf, Grid(desi_rows()))
    cells, totals = tile(kept)
    files = build(south(cells, totals))
    if args.build:
        RELEASE.mkdir()
        for name, body in files.items():
            (RELEASE / name).parent.mkdir(parents=True, exist_ok=True)
            (RELEASE / name).write_bytes(body)
    print("6dFGS reliable redshifts", len(sixdf), "of which DESI also measured", matched)
    for depth, counts in enumerate(totals):
        print("Level", depth, "keeps", counts[0], "in", len(cells[depth]), "tiles")
    print("Tiles", sum(len(b) for n, b in files.items() if n.startswith("south/")), "bytes")
    print("Manifest SHA-256", hashlib.sha256(files["manifest.json"]).hexdigest())
    for name, body in files.items():
        if (RELEASE / name).read_bytes() != body:
            raise SystemExit(f"Release differs at {name}")


if __name__ == "__main__":
    main()
