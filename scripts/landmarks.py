"""Build 1.4.0: the five landmarks of 1.0.1 joined by the earliest galaxies confirmed by spectrum.

Every other file of 1.3.0 is carried byte for byte, the sky tiles included. Only
`landmarks.json` and the manifest change. Run it without options to compare every byte of
the saved release; `--build` writes the release into an absent directory.
"""

import argparse
import hashlib
import json

from scripts import build_release as first
from scripts import desi

VERSION = "1.4.0"
RELEASES = first.RELEASE.parent
RELEASE = RELEASES / VERSION
BASE = RELEASES / "1.3.0"

# How the credit names the five papers of 1.0.1.
FIRST_CREDITS = (
    "[Schmidt 1963](schmidt1963Quasar)",
    "[Swinbank et al. 2010](swinbank2010Galaxy)",
    "[Venemans et al. 2012](venemans2012Quasar)",
    "[Bunker et al. 2023](bunker2023GNz11)",
    "[Schouws et al. 2025](schouws2025Jades)",
)

# Each redshift is a published spectroscopic measurement, read from its paper: source key,
# id, name, redshift, reference and how the credit names the paper. The five of 1.0.1 stay
# as they were.
EARLIEST = (
    ("naidu2026MomZ14", "mom-z14", "MoM-z14", 14.44,
     "https://doi.org/10.33232/001c.156033", "[Naidu et al. 2026](naidu2026MomZ14)"),
    ("carniani2024Z14", "jades-gs-z14-1", "JADES-GS-z14-1", 13.90,
     "https://doi.org/10.1038/s41586-024-07860-9", "[Carniani et al. 2024](carniani2024Z14)"),
    ("donnan2026PanZ14", "pan-z14-1", "PAN-z14-1", 13.53,
     "https://doi.org/10.3847/1538-4357/ae5c05", "[Donnan et al. 2026](donnan2026PanZ14)"),
    ("curtisLake2023Jades", "jades-gs-z13-0", "JADES-GS-z13-0", 13.20,
     "https://doi.org/10.1038/s41550-023-01918-w",
     "[Curtis-Lake et al. 2023](curtisLake2023Jades)"),
    # The systemic redshift; the Lyman-α line itself is at 13.05.
    ("witstok2025Lya", "jades-gs-z13-1-la", "JADES-GS-z13-1-LA", 13.01,
     "https://doi.org/10.1038/s41586-025-08779-5", "[Witstok et al. 2025](witstok2025Lya)"),
    # From its carbon lines, finer than the break's 12.63 in Curtis-Lake et al. (2023).
    ("deugenio2024Z12", "jades-gs-z12-0", "JADES-GS-z12-0", 12.482,
     "https://doi.org/10.1051/0004-6361/202348636", "[D’Eugenio et al. 2024](deugenio2024Z12)"),
    ("wang2023Uncover", "uncover-z12", "UNCOVER-z12", 12.393,
     "https://doi.org/10.3847/2041-8213/acfe07", "[Wang et al. 2023](wang2023Uncover)"),
    ("zavala2024Ghz2", "ghz2", "GHZ2/GLASS-z12", 12.3327,
     "https://doi.org/10.3847/2041-8213/ad8f38", "[Zavala et al. 2024](zavala2024Ghz2)"),
    ("curtisLake2023Jades", "jades-gs-z11-0", "JADES-GS-z11-0", 11.58,
     "https://doi.org/10.1038/s41550-023-01918-w",
     "[Curtis-Lake et al. 2023](curtisLake2023Jades)"),
    ("arrabalHaro2023", "maisies-galaxy", "Maisie’s Galaxy", 11.416,
     "https://doi.org/10.1038/s41586-023-06521-7", "[Arrabal Haro et al. 2023](arrabalHaro2023)"),
    ("arrabalHaro2023", "ceers2-588", "CEERS2_588", 11.043,
     "https://doi.org/10.1038/s41586-023-06521-7", "[Arrabal Haro et al. 2023](arrabalHaro2023)"),
)

ROWS = first.OBSERVATIONS + tuple(row[:5] for row in EARLIEST)
SOURCES = list(dict.fromkeys(row[0] for row in ROWS))


def landmarks():
    credits = list(dict.fromkeys(FIRST_CREDITS + tuple(row[5] for row in EARLIEST)))
    named = ", ".join(credits[:-1]) + " and " + credits[-1]
    return first.encode({
        "schemaVersion": 1,
        "sources": SOURCES + ["hogg1999Distances", "planck2018Cosmology"],
        "credit": (
            "Redshifts from " + named + ". "
            "Histeclipse calculations based on [Hogg 1999](hogg1999Distances) "
            "and [Planck Collaboration 2020](planck2018Cosmology)."
        ),
        "licence": "none stated",
        "accessed": "2026-12-21",
        "changes": (
            f"Selected {len(ROWS)} spectroscopic redshifts. "
            "Modelled cosmic age at emission, light travel time and the region’s distances "
            "today and at emission."
        ),
        "units": "Redshift is dimensionless. Gyr means billion years and Gly means billion light-years.",
        "model": (
            f"Flat ΛCDM with H₀ = {first.H0} km/s/Mpc, Ωm = {first.MATTER} "
            f"and effective Ωr = {first.RADIATION:.7f}."
        ),
        "records": [first.record(*row[1:5]) for row in ROWS],
    })


def build():
    """Every file of 1.3.0, its manifest's datasets checked, with new landmarks and manifest."""
    manifest = json.loads((BASE / "manifest.json").read_bytes())
    out = {
        path.relative_to(BASE).as_posix(): path.read_bytes()
        for path in sorted(BASE.rglob("*"))
        if path.is_file()
    }
    for entry in manifest["datasets"]:
        if hashlib.sha256(out[entry["file"]]).hexdigest() != entry["sha256"]:
            raise ValueError(f"Corrupt base dataset: {entry['file']}")
    body = landmarks()
    out["landmarks.json"] = body
    manifest["release"] = VERSION
    for entry in manifest["datasets"]:
        if entry["id"] == "landmarks":
            entry.update(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
    out["manifest.json"] = desi.encode(manifest)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Write a new immutable release")
    args = parser.parse_args()
    files = build()
    if args.build:
        RELEASE.mkdir()
        for name, body in files.items():
            (RELEASE / name).parent.mkdir(parents=True, exist_ok=True)
            (RELEASE / name).write_bytes(body)
    saved = {p.relative_to(RELEASE).as_posix() for p in RELEASE.rglob("*") if p.is_file()}
    if saved != set(files):
        raise SystemExit("Release files differ from the build")
    for name, body in files.items():
        if (RELEASE / name).read_bytes() != body:
            raise SystemExit(f"Release differs at {name}")
    print("Manifest SHA-256", hashlib.sha256(files["manifest.json"]).hexdigest())


if __name__ == "__main__":
    main()
