"""Build clusters-1.0.0: stars of the globular cluster Omega Centauri that Hubble measured one by one.

The oMEGACat II catalogue (Haeberle et al. 2024, ApJ 970, 192, doi:10.3847/1538-4357/ad47f5) gives
the place, motion and light of 1.4 million stars, out to about the cluster's half-light radius. This
keeps the bright ones, and close to the centre the faint ones too, to draw the cluster from outside
and from within.

Where a star is on the sky, how it moves across it, and its light and colour are as measured. How far
in front of the centre or behind it a star lies was not measured. It is drawn from a model: the
cluster is taken as round, and the stars to thin out with distance from the centre as their counts on
the sky do (`thinning`). Each star is then put in front or behind at random, as often as that model
has stars there. One that falls outside the ball that is published is left out. So the ball is as
crowded as the model at every depth, and no star is placed twice or made up.

Motions are across the sky, against the cluster's own. Most are Hubble's. Where the catalogue has none
of Hubble's, mainly for the brightest, Gaia's is taken, with the cluster's own motion off. A star with
neither is left out, and so is one that moves too fast to be the cluster's: it is most likely in front
or behind. The seven fast stars at the centre (Haeberle et al. 2024, Nature 631, 285) are left out
too, since the viewer draws them from that paper's own table.

A star is ten bytes, little-endian: places east and north of the centre and away from us as signed
16-bit steps, motions east and north as signed bytes, then its F625W magnitude and its F435W-F625W
colour as unsigned bytes.
"""

import argparse
from bisect import bisect_left
import hashlib
import json
from math import cos, hypot, inf, isfinite, log, log1p, pi, radians
import mmap
from pathlib import Path
import struct

VERSION = "clusters-1.0.0"
RELEASE = Path(__file__).resolve().parents[1] / "docs" / "releases" / VERSION
NAME = "omega-centauri"

CHECKSUMS = {
    "astrometry.fits": "88dc753b9ee4c9a11477b55cd16d4355994bf10621668af73b923356c7fd01b5",
    "F435W_photometry.fits": "9340c8dc4fe40060345532ad42194ceb2805b998fc712639c18206ee28ca6be1",
    "F625W_photometry.fits": "18e74524cf11b07780e3c7f0066a0bcec17c474c1194d45b5f14fda831fad81a",
}

# Where places are measured from: the spot at which the lightest black hole that Haeberle et al. find,
# 8,200 Suns, would do to hold the fast stars. The cluster's own centre (Anderson & van der Marel 2010,
# ApJ 710, 1032: 201.6968333, -47.4795694) is about 0.4 arcseconds away.
CENTRE = (201.6966908, -47.4795066)
REACH = 265  # arcseconds: as far as the catalogue covers all the way round
BRIGHT = 18.5  # F625W magnitude
CORE = 20  # arcseconds from the centre, in space, within which fainter stars are kept too
FASTEST = 3.0  # mas a year against the cluster: a faster one is taken for a passer-by
# Gaia's motion less Hubble's, for the 2,992 stars under G = 16 that both measured well (medians).
CLUSTER_MOTION = (-3.270, -6.723)
# The stars on the sky thin out as (1 + (r / SCALE)^2)^-SLOPE, found by `thinning`.
SCALE, SLOPE = 180, 1.4
FAST = {532867, 475236, 1422379, 476492, 509644, 476467, 510061}

STAR = struct.Struct("<hhhbbBB")
STEPS = 32767
MOTION = 0.03  # mas a year per step
MAGNITUDE = {"low": 8, "per": 14}
COLOUR = {"low": -1, "per": 40}
NO_COLOUR = 255
NULL = 999999


class Table:
    """Columns of numbers from the one table of a FITS file, read in place."""

    SIZES = {"D": 8, "K": 8, "J": 4, "E": 4, "A": 1}

    def __init__(self, data):
        self.data = data
        _, start = self.header(0)
        cards, self.start = self.header(start)
        self.rows, self.stride = int(cards["NAXIS2"]), int(cards["NAXIS1"])
        self.columns, offset = {}, 0
        for index in range(1, int(cards["TFIELDS"]) + 1):
            form = cards[f"TFORM{index}"].strip("' ")
            count = int(form[:-1] or 1)
            self.columns[cards[f"TTYPE{index}"].strip("' ")] = (offset, form[-1])
            offset += count * self.SIZES[form[-1]]
        if offset != self.stride:
            raise ValueError("Unexpected columns")

    def header(self, at):
        cards = {}
        while True:
            block = self.data[at:at + 2880].decode("ascii")
            if len(block) < 2880:
                raise ValueError("Truncated FITS header")
            at += 2880
            for card in (block[i:i + 80] for i in range(0, 2880, 80)):
                if card.rstrip() == "END":
                    return cards, at
                if card[8:10] == "= ":
                    cards[card[:8].strip()] = card[10:].split(" /")[0].strip()

    def column(self, name):
        offset, form = self.columns[name]
        item = struct.Struct({"D": ">d", "K": ">q"}[form])
        first = self.start + offset
        return [item.unpack_from(self.data, first + row * self.stride)[0] for row in range(self.rows)]


def chance(name):
    """A number from 0 up to 1 that is a star's own, and the same each time."""
    return int.from_bytes(hashlib.sha256(name.encode()).digest()[:7], "big") / 2**56


def thinning(radii, reach=REACH):
    """The scale and slope that best fit stars counted by how far from the centre they lie."""
    counts = [0] * reach
    for radius in radii:
        if radius < reach:
            counts[int(radius)] += 1
    total, best = sum(counts), (-inf, 0, 0)
    for scale in range(100, 400, 10):
        logs = sum(n * log1p(((i + 0.5) / scale)**2) for i, n in enumerate(counts))
        for tenth in range(11, 50):
            slope = tenth / 10
            inside = pi * scale**2 * ((1 + (reach / scale)**2)**(1 - slope) - 1) / (1 - slope)
            best = max(best, (-slope * logs - total * log(inside), scale, slope))
    return best[1:]


class Depth:
    """How far before or behind the centre stars lie, given how far beside it: the density that
    thins out on the sky as `thinning` has it goes as (1 + s^2)^-(SLOPE + 1/2), with s the depth
    over the square root of SCALE^2 + r^2."""

    FAR, FINE = 40, 200

    def __init__(self, scale=SCALE, slope=SLOPE):
        self.scale, self.power = scale, -(slope + 0.5)
        self.sums, total, before = [0.0], 0.0, 1.0
        for step in range(1, self.FAR * self.FINE + 1):
            now = (1 + (step / self.FINE)**2)**self.power
            total += (before + now) / 2
            self.sums.append(total)
            before = now

    def share(self, s):
        """The share of stars no deeper than s, before or behind."""
        whole = min(s, self.FAR) * self.FINE
        low = min(int(whole), len(self.sums) - 2)
        sums = self.sums
        return (sums[low] + (whole - low) * (sums[low + 1] - sums[low])) / sums[-1]

    def place(self, radius, draw):
        """The depth for a draw from 0 to 1: half of the draws are before the centre."""
        side, draw = (-1, 1 - 2 * draw) if draw < 0.5 else (1, 2 * draw - 1)
        target = draw * self.sums[-1]
        high = max(1, min(bisect_left(self.sums, target), len(self.sums) - 1))
        low = high - 1
        step = low + (target - self.sums[low]) / (self.sums[high] - self.sums[low])
        return side * step / self.FINE * hypot(self.scale, radius)


def verified(path):
    """The bytes of a raw file, whole and as they were reviewed."""
    with path.open("rb") as file:
        data = mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ)
    if hashlib.sha256(data).hexdigest() != CHECKSUMS[path.name]:
        raise ValueError(f"Unexpected bytes in {path.name}")
    return data


def catalogue(folder):
    """The catalogue's rows, one star each: (id, RA, Dec, motion or none, F435W, F625W)."""
    sky, blue, red = (Table(verified(folder / name)) for name in CHECKSUMS)
    if not sky.rows == blue.rows == red.rows or blue.column("ID") != red.column("ID"):
        raise ValueError("The catalogue's files do not list the same stars")
    # The astrometry leaves the ID of some stars empty. The rows are in the same order in all three.
    ids = blue.column("ID")
    if any(a not in (b, NULL) for a, b in zip(sky.column("ID"), ids)):
        raise ValueError("The catalogue's files do not list the stars in one order")
    hubble = zip(sky.column("pmra"), sky.column("pmdec"))
    gaia = zip(sky.column("gaia_pmra"), sky.column("gaia_pmdec"))
    for star, ra, dec, own, other, b, r in zip(
            ids, sky.column("RA"), sky.column("DEC"), hubble, gaia,
            blue.column("corrected_mag"), red.column("corrected_mag")):
        measured = "hubble" if isfinite(own[0]) else "gaia" if isfinite(other[0]) else None
        motion = own if measured == "hubble" else tuple(
            value - mean for value, mean in zip(other, CLUSTER_MOTION))
        yield star, ra, dec, measured, motion, b, r


def chosen(rows, depth):
    """The stars published, in an order that is random: the first few are a fair sample too."""
    east = cos(radians(CENTRE[1])) * 3600
    stars = []
    for star, ra, dec, measured, motion, blue, red in rows:
        if measured is None or not isfinite(red) or star in FAST:
            continue
        x, y = (ra - CENTRE[0]) * east, (dec - CENTRE[1]) * 3600
        radius, reach = hypot(x, y), REACH if red < BRIGHT else CORE
        if radius >= reach or hypot(*motion) >= FASTEST:
            continue
        z = depth.place(radius, chance(f"{NAME} depth {star}"))
        if hypot(radius, z) >= reach:
            continue
        stars.append({"id": star, "at": (x, y, z), "motion": motion, "by": measured,
                      "light": red, "colour": blue - red if isfinite(blue) else None})
    return sorted(stars, key=lambda item: chance(f"{NAME} order {item['id']}"))


def byte(value, scale, most=255):
    return min(most, max(0, round((value - scale["low"]) * scale["per"])))


def pack(item):
    colour = item["colour"]
    return STAR.pack(*(round(value / REACH * STEPS) for value in item["at"]),
                     *(round(value / MOTION) for value in item["motion"]),
                     byte(item["light"], MAGNITUDE),
                     NO_COLOUR if colour is None else byte(colour, COLOUR, NO_COLOUR - 1))


def encode(data):
    return (json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n").encode()


def release(stars):
    """Every file of the release, by name."""
    body = b"".join(pack(item) for item in stars)
    index = encode({
        "schemaVersion": 1,
        "sources": ["haberle2024Catalogue", "gaiaDr3"],
        "credit": (
            "Häberle, M. et al. (2024), oMEGACat. II. Photometry and Proper Motions for 1.4 Million Stars in "
            "Omega Centauri and Its Rotation in the Plane of the Sky, ApJ 970, 192, "
            "doi:10.3847/1538-4357/ad47f5; data at doi:10.5281/zenodo.11104046. Based on observations made with "
            "the NASA/ESA Hubble Space Telescope. Motions of the brightest stars: ESA/Gaia/DPAC"
        ),
        "licence": "CC BY 4.0; Gaia’s motions CC BY-NC 3.0 IGO",
        "accessed": "2027-01-01",
        "changes": (
            f"The stars brighter than magnitude {BRIGHT} in F625W within {REACH} arcseconds of the centre, and "
            f"fainter ones within {CORE}, whose motion was measured and is under {FASTEST:g} mas a year against "
            "the cluster’s own. How far each lies before or behind the centre was not measured: it is drawn from "
            "a round model whose stars thin out as they do on the sky. The centre here is where a black hole of "
            "8,200 Suns would do to hold the cluster’s fast stars (Häberle et al. 2024, Nature 631, 285), about 0.4 "
            "arcseconds from the cluster’s own. Places, motions, light and colour are rounded"
        ),
        "centre": {"ra": CENTRE[0], "dec": CENTRE[1]},
        "reachArcsec": REACH,
        "coreArcsec": CORE,
        "model": {"scaleArcsec": SCALE, "slope": SLOPE},
        "encoding": {"steps": STEPS, "motion": MOTION, "magnitude": MAGNITUDE, "colour": COLOUR,
                     "noColour": NO_COLOUR},
        "count": len(stars),
        "gaiaMotions": sum(item["by"] == "gaia" for item in stars),
        "file": f"{NAME}/stars.bin",
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
    })
    return {
        f"{NAME}/stars.bin": body,
        f"{NAME}.json": index,
        "manifest.json": encode({
            "schemaVersion": 1, "source": "universe", "release": VERSION,
            "datasets": [{"id": NAME, "file": f"{NAME}.json", "bytes": len(index),
                          "sha256": hashlib.sha256(index).hexdigest()}],
        }),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path, help="folder of the three FITS files of Zenodo record 11104046")
    parser.add_argument("--build", action="store_true", help="write a new immutable release")
    args = parser.parse_args()
    rows = list(catalogue(args.catalogue))
    east = cos(radians(CENTRE[1])) * 3600
    fitted = thinning(hypot((ra - CENTRE[0]) * east, (dec - CENTRE[1]) * 3600)
                      for _, ra, dec, _, _, _, red in rows if red < BRIGHT)
    if fitted != (SCALE, SLOPE):
        raise SystemExit(f"The stars thin out with scale and slope {fitted}, not {(SCALE, SLOPE)}")
    stars = chosen(rows, Depth())
    files = release(stars)
    if args.build:
        (RELEASE / NAME).mkdir(parents=True)
        for name, body in files.items():
            (RELEASE / name).write_bytes(body)
    for name, body in files.items():
        if (RELEASE / name).read_bytes() != body:
            raise SystemExit(f"Release differs at {name}")
    print(len(stars), "stars,", sum(item["light"] >= BRIGHT for item in stars), "of them faint ones at the centre,",
          sum(item["by"] == "gaia" for item in stars), "with Gaia's motion,",
          sum(len(body) for body in files.values()), "bytes")
    print("Manifest SHA-256", hashlib.sha256(files["manifest.json"]).hexdigest())


if __name__ == "__main__":
    main()
