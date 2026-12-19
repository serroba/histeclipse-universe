"""Rebuild the first universe data release offline with the Python standard library."""

import argparse
import hashlib
import json
from math import fsum, sqrt
from pathlib import Path

VERSION = "1.0.1"
RELEASE = Path(__file__).resolve().parents[1] / "docs" / "releases" / VERSION

# Each redshift is a published measurement. The four other numbers in each record
# are calculated here, ignoring peculiar motion and gravitational redshift.
OBSERVATIONS = (
    ("schmidt1963Quasar", "3c-273", "3C 273", 0.158, "https://doi.org/10.1038/1971040a0"),
    ("swinbank2010Galaxy", "smm-j2135-0102", "SMM J2135−0102", 2.3259,
     "https://arxiv.org/abs/1003.3674"),
    ("venemans2012Quasar", "ulas-j1120-0641", "ULAS J1120+0641", 7.0842,
     "https://arxiv.org/abs/1203.5844"),
    ("bunker2023GNz11", "gn-z11", "GN-z11", 10.603, "https://arxiv.org/abs/2302.07256"),
    ("schouws2025Jades", "jades-gs-z14-0", "JADES-GS-z14-0", 14.1793,
     "https://arxiv.org/abs/2409.20549"),
)

# Planck 2018 VI, TT,TE,EE+lowE+lensing+BAO. For this illustration, represent
# radiation by a constant effective density term and omit neutrino transitions.
H0 = 67.66  # km/s/Mpc
HUBBLE_GYR = 3.085677581491367e19 / H0 / (365.25 * 86400 * 1e9)
MATTER = 0.3111
RADIATION = 0.0000914
LAMBDA = 1 - MATTER - RADIATION


def integrate(start, stop, *, time):
    """Simpson integration in scale factor a. Multiplying E(a) by a² cancels
    the singularity at zero. Distances are in Gly because c is one Gly/Gyr.
    """
    intervals = 8192
    width = (stop - start) / intervals

    def integrand(a):
        denominator = sqrt(RADIATION + MATTER * a + LAMBDA * a**4)
        return (a if time else 1) / denominator

    inner = fsum((4 if i % 2 else 2) * integrand(start + i * width)
                 for i in range(1, intervals))
    return (integrand(start) + inner + integrand(stop)) * width * HUBBLE_GYR / 3


def record(identifier, name, redshift, reference):
    a = 1 / (1 + redshift)
    distance = integrate(a, 1, time=False)
    return {
        "id": identifier,
        "name": name,
        "redshift": redshift,
        "ageGyr": round(integrate(0, a, time=True), 3),
        "lookbackGyr": round(integrate(a, 1, time=True), 3),
        "comovingGly": round(distance, 3),
        "emissionGly": round(a * distance, 3),
        "reference": reference,
    }


def encode(data):
    return (json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def build():
    landmarks = encode({
        "schemaVersion": 1,
        "sources": [row[0] for row in OBSERVATIONS] + ["hogg1999Distances", "planck2018Cosmology"],
        "credit": (
            "Redshifts from [Schmidt 1963](schmidt1963Quasar), "
            "[Swinbank et al. 2010](swinbank2010Galaxy), "
            "[Venemans et al. 2012](venemans2012Quasar), "
            "[Bunker et al. 2023](bunker2023GNz11) and "
            "[Schouws et al. 2025](schouws2025Jades). "
            "Histeclipse calculations based on [Hogg 1999](hogg1999Distances) "
            "and [Planck Collaboration 2020](planck2018Cosmology)."
        ),
        "licence": "none stated",
        "accessed": "2026-12-19",
        "changes": (
            "Selected five spectroscopic redshifts. Modelled cosmic age at emission, "
            "light travel time and the region’s distances today and at emission."
        ),
        "units": "Redshift is dimensionless. Gyr means billion years and Gly means billion light-years.",
        "model": f"Flat ΛCDM with H₀ = {H0} km/s/Mpc, Ωm = {MATTER} and effective Ωr = {RADIATION:.7f}.",
        "records": [record(*row[1:]) for row in OBSERVATIONS],
    })
    manifest = encode({
        "schemaVersion": 1,
        "source": "universe",
        "release": VERSION,
        "datasets": [{
            "id": "landmarks",
            "file": "landmarks.json",
            "bytes": len(landmarks),
            "sha256": hashlib.sha256(landmarks).hexdigest(),
        }],
    })
    return {"landmarks.json": landmarks, "manifest.json": manifest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify committed files without writing")
    args = parser.parse_args()
    for name, payload in build().items():
        path = RELEASE / name
        if args.check:
            if not path.is_file() or path.read_bytes() != payload:
                raise SystemExit(f"Missing or stale release file {path}")
        else:
            RELEASE.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)


if __name__ == "__main__":
    main()
