"""Build milkyway-1.0.0: a fair sample of the bright stars Gaia measured, out to 10,000 light-years.

ESA's Gaia DR4 lists two billion stars. The query below keeps those within 10,000 light-years whose
parallax is at least ten times its stated error and that give off some five times the Sun's light or
more (absolute G magnitude under 3, dust not allowed for). Stars that bright pass the cut on parallax
nearly as often at the edge as close by, so the sample does not thin out with distance as one cut on
quality alone does. Gaia's random_index then picks some 1 in 34 of them, without favour.

Each parallax has Gaia's tentative_parallax_bias taken off it, as ESA asks. The distance is one over
the result. A star is eight bytes, little-endian: x, y and z as signed 16-bit steps of 10,000 / 32,767
light-years from the Sun (ICRS axes), then its absolute G magnitude and its BP-RP colour as unsigned
bytes. The four parts hold a quarter of the range of random_index each, so any one of them is a fair
sample by itself.

The viewer already draws the Hipparcos stars whose parallax is at least five times its error. Those
found in this sample too are listed by their place in it, so none is drawn twice.
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
from math import cos, floor, log10, pi, radians, sin
from pathlib import Path
import struct

VERSION = "milkyway-1.0.0"
RELEASE = Path(__file__).resolve().parents[1] / "docs" / "releases" / VERSION

REACH = 10_000  # light-years
LY_PER_PC = 3.261563777
INDEX_END = 58_500_000
PARTS = 4
MIN_OVER_ERROR = 10
FAINTEST = 3
STEPS = 32767
STAR = struct.Struct("<hhhBB")
# A byte b stands for low + b / per: absolute magnitudes from -12 to 3, colours from -1 to 5.35.
MAGNITUDE = {"low": -12, "per": 17}
COLOUR = {"low": -1, "per": 40}
NO_COLOUR = 255

QUERY = """
SELECT source_id, random_index, ra, dec, ref_epoch, parallax, parallax_error,
  tentative_parallax_bias, pmra, pmdec, phot_g_mean_mag, bp_rp, ruwe
FROM gaiadr4.gaia_source
WHERE random_index >= {low} AND random_index < {high}
  AND (parallax-tentative_parallax_bias) > 0.32615638
  AND (parallax-tentative_parallax_bias)/parallax_error >= 10
  AND (phot_g_mean_mag+5*LOG10((parallax-tentative_parallax_bias)/100)) < 3
"""

CHECKSUMS = {
    "gaia-bright-00.csv": "8f60688b035675530bb5a4b5450a18e222ce767ffe01d247a2e4a1e47f6b4cf0",
    "gaia-bright-01.csv": "09110eb8b4bbffe7e70e27c4ccdaedcdcf246b5bc017255050dbd49c0dee8e68",
    "gaia-bright-02.csv": "d50ecf75abbb913e17f9d40d9f57ead47323e68a49134e7b07d485945907d460",
    "gaia-bright-03.csv": "f9b88c451d66cf28744687677ddcc83564e19f1144bea6a0b0d35253ec6f5440",
    "gaia-bright-04.csv": "57066f958d00d18dbf057e4bfcb5e90889028e5a7f5e18d13f31dea38d281124",
    "gaia-bright-05.csv": "33a494b15b328cc17ced29d1a9285bfbe3d9cd61e170940294cb15c735477ed1",
    "gaia-bright-06.csv": "65272834bc2a0fd608ef00ff4f0172420ed28f08a1b3429b77192095fc8d2800",
    "gaia-bright-07.csv": "b8b35f5f61622e8f92d0c919f888b73593a279c05eea636c7add9c59b18e364e",
    "gaia-bright-08.csv": "96628e3bc49b41ca3d4d4184ea1fb5142e83a70a79a92abaddd86a96cd9eda74",
    "gaia-bright-09.csv": "ef7800332a0b02b198aa65f6f7c2b514922e2a221b2fddfa919e9c9d51e5bcd8",
    "gaia-bright-10.csv": "faaeff4035be8c546b312a55e08f19d463ec7400b8348844798dcd8541a365cf",
    "gaia-bright-11.csv": "3ee2ece8982bec058de62cd306375ad8e3f18a716dcaf66713e1e682ef8a25ba",
    "gaia-bright-12.csv": "c81460e49f0b48581aca96ed00d0baf4accff4c10d6aec25a25a2e54189fd1dc",
    "gaia-bright-13.csv": "104cb887a67d5cb2b766da0b334e12f42ec76442d74d7865ae0987ad09a2e7e6",
    "gaia-bright-14.csv": "9203b5c8ff9baf7f69e78a5182aa5c945da9f1f561439abc53e3ff027f0ea60f",
    "gaia-bright-15.csv": "a6c322ed595d454723c5011fc173d4a248cb605dd6a966e69e267cb5fd0412ef",
}
HIPPARCOS_SHA256 = "e0e1e94344ada0010a1843c03cd4fc0e5276d28c5e2770bd86b7361ecc0fe10d"
HIPPARCOS_DRAWN = 49_454
# A Hipparcos star and a Gaia star are one when, both moved to J2000, they lie this close on the sky
# and look this much alike in brightness (V against G). As close as SURE_ARCSEC, brightness is not
# asked: some stars vary.
SAME_ARCSEC = 2.0
SURE_ARCSEC = 0.1
SAME_MAGNITUDES = 1.5


def verified(data, digest, name):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected bytes in {name}")
    return data


def number(text):
    text = (text or "").strip()
    return float(text) if text else None


def star(row):
    """A star as drawn: light-years, absolute magnitude, colour, and its place at J2000."""
    parallax = float(row["parallax"]) - float(row["tentative_parallax_bias"])
    magnitude = float(row["phot_g_mean_mag"])
    absolute = magnitude + 5 * log10(parallax / 100)
    distance = 1000 / parallax * LY_PER_PC
    if not (distance <= REACH + 0.01 and parallax / float(row["parallax_error"]) >= MIN_OVER_ERROR - 1e-3
            and absolute < FAINTEST):
        raise ValueError(f"Star {row['source_id']} is outside the sample")
    ra, dec = float(row["ra"]), float(row["dec"])
    alpha, delta = radians(ra), radians(dec)
    back = 2000 - float(row["ref_epoch"])
    return {
        "index": int(row["random_index"]),
        "id": int(row["source_id"]),
        "at": (distance * cos(delta) * cos(alpha), distance * cos(delta) * sin(alpha),
               distance * sin(delta)),
        "absolute": absolute,
        "colour": number(row["bp_rp"]),
        "magnitude": magnitude,
        "ra2000": ra + (number(row["pmra"]) or 0) * back / 3.6e6 / cos(delta),
        "dec2000": dec + (number(row["pmdec"]) or 0) * back / 3.6e6,
    }


def byte(value, scale, most=255):
    return min(most, max(0, round((value - scale["low"]) * scale["per"])))


def pack(item):
    steps = [min(STEPS, max(-STEPS, round(value / REACH * STEPS))) for value in item["at"]]
    colour = item["colour"]
    return STAR.pack(*steps, byte(item["absolute"], MAGNITUDE),
                     NO_COLOUR if colour is None else byte(colour, COLOUR, NO_COLOUR - 1))


def hipparcos(lines):
    """The Hipparcos stars the viewer draws: (RA, Dec, V) at J2000 in degrees."""
    fields, inside, drawn = [], False, []
    for line in lines:
        if line.startswith("line[1] = "):
            fields = line.removeprefix("line[1] = ").split()
        elif line.startswith("<DATA>"):
            inside = True
        elif line.startswith("<END>"):
            break
        elif inside and line.strip():
            row = dict(zip(fields, line.split("|")))
            values = [number(row.get(name)) for name in (
                "hip_number", "vmag", "ra_deg", "dec_deg", "parallax", "parallax_error")]
            if None in values:
                continue
            _, magnitude, ra, dec, parallax, error = values
            if error <= 0 or parallax <= 0 or parallax / error < 5:
                continue
            years = 2000 - 1991.25
            dec2000 = dec + (number(row.get("pm_dec")) or 0) * years / 3.6e6
            ra2000 = ra + (number(row.get("pm_ra")) or 0) * years / 3.6e6 / cos(radians(dec))
            drawn.append((ra2000, dec2000, magnitude))
    return drawn


def same(stars, drawn):
    """Places in the sample of the stars that are among those already drawn."""
    bands = {}
    for item in drawn:
        bands.setdefault(floor(item[1] * 100), []).append(item)
    found = []
    for place, item in enumerate(stars):
        if item["magnitude"] > 14:
            continue
        band = floor(item["dec2000"] * 100)
        for ra, dec, magnitude in (near for b in (band - 1, band, band + 1) for near in bands.get(b, ())):
            east = ((item["ra2000"] - ra + 180) % 360 - 180) * cos(radians(dec)) * 3600
            north = (item["dec2000"] - dec) * 3600
            alike = abs(item["magnitude"] - magnitude) <= SAME_MAGNITUDES
            if east**2 + north**2 <= (SAME_ARCSEC if alike else SURE_ARCSEC)**2:
                found.append(place)
                break
    return found


def encode(data):
    return (json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n").encode()


def release(stars, drawn):
    """Every file of the release, by name."""
    stars = sorted(stars, key=lambda item: item["index"])
    if len({item["id"] for item in stars}) != len(stars):
        raise ValueError("A star is listed twice")
    files, parts = {}, []
    for part in range(PARTS):
        low, high = (INDEX_END * edge // PARTS for edge in (part, part + 1))
        body = b"".join(pack(item) for item in stars if low <= item["index"] < high)
        name = f"stars/{part}.bin"
        files[name] = body
        parts.append({"file": name, "count": len(body) // STAR.size, "bytes": len(body),
                      "sha256": hashlib.sha256(body).hexdigest()})
    if sum(part["count"] for part in parts) != len(stars):
        raise ValueError("A star is outside the range of random_index")
    files["stars.json"] = encode({
        "schemaVersion": 1,
        "sources": ["gaiaDr4Catalogue", "gaiaDr4ParallaxBias", "prusti2016Gaia"],
        "credit": (
            "ESA/Gaia/DPAC. This work has made use of data from the European Space Agency (ESA) mission "
            "Gaia (https://www.cosmos.esa.int/gaia), processed by the Gaia Data Processing and Analysis "
            "Consortium (DPAC, https://www.cosmos.esa.int/web/gaia/dpac/consortium). Funding for the DPAC "
            "has been provided by national institutions, in particular the institutions participating in "
            "the Gaia Multilateral Agreement."
        ),
        "licence": "CC BY-NC 3.0 IGO",
        "accessed": "2026-12-28",
        "changes": (
            "A sample of Gaia DR4: about 1 in 34, by random_index, of the stars within 10,000 light-years "
            "whose parallax is at least ten times its error and whose absolute G magnitude is under 3, "
            "with dust not allowed for. Distances are one over the parallax with ESA's tentative bias "
            "taken off. Places, light and colour are rounded"
        ),
        "epoch": 2017.5,
        "reachLy": REACH,
        "minParallaxOverError": MIN_OVER_ERROR,
        "faintestAbsolute": FAINTEST,
        "encoding": {"steps": STEPS, "magnitude": MAGNITUDE, "colour": COLOUR, "noColour": NO_COLOUR},
        "count": len(stars),
        "parts": parts,
        "hipparcos": same(stars, drawn),
    })
    index = files["stars.json"]
    files["manifest.json"] = encode({
        "schemaVersion": 1, "source": "universe", "release": VERSION,
        "datasets": [{"id": "stars", "file": "stars.json", "bytes": len(index),
                      "sha256": hashlib.sha256(index).hexdigest()}],
    })
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gaia", type=Path, help="folder of gaia-bright-00.csv to gaia-bright-15.csv")
    parser.add_argument("hipparcos", type=Path, help="heasarc_hipparcos.tdat.gz")
    parser.add_argument("--build", action="store_true", help="write a new immutable release")
    args = parser.parse_args()
    stars = []
    for name, digest in CHECKSUMS.items():
        text = verified((args.gaia / name).read_bytes(), digest, name).decode("ascii")
        stars += [star(row) for row in csv.DictReader(io.StringIO(text))]
    table = gzip.decompress(verified(args.hipparcos.read_bytes(), HIPPARCOS_SHA256, "Hipparcos"))
    drawn = hipparcos(table.decode("latin-1").splitlines())
    if len(drawn) != HIPPARCOS_DRAWN:
        raise ValueError(f"The viewer draws {HIPPARCOS_DRAWN} Hipparcos stars, not {len(drawn)}")
    files = release(stars, drawn)
    if args.build:
        (RELEASE / "stars").mkdir(parents=True)
        for name, body in files.items():
            (RELEASE / name).write_bytes(body)
    for name, body in files.items():
        if (RELEASE / name).read_bytes() != body:
            raise SystemExit(f"Release differs at {name}")
    index = json.loads(files["stars.json"])
    print(index["count"], "stars,", len(index["hipparcos"]), "of them Hipparcos stars,",
          sum(len(body) for body in files.values()), "bytes")
    print("Manifest SHA-256", hashlib.sha256(files["manifest.json"]).hexdigest())


if __name__ == "__main__":
    main()
