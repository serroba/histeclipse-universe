"""Package the seven approved photographs and registered overlays from private staging."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1] / "docs" / "releases"
RELEASE = "apollo-1.0.0"
LROC = "https://lroc.im-ldi.com/data/support/featured_sites/Apollo/"
NASA = "https://www.nasa.gov/wp-content/uploads/2023/03/as12-48-7134_0.jpg"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pack(record):
    return (json.dumps(record, separators=(",", ":")) + "\n").encode()


def build(archive):
    ledger = json.loads(Path(__file__).with_name("apollo.json").read_text())
    files = {}

    def photo(item):
        raw = (archive / item["file"]).read_bytes()
        if digest(raw) != item["sha256"]:
            raise ValueError(item["file"])
        data = subprocess.run(
            ["cwebp", "-quiet", "-lossless", "-m", "6", "-o", "-", "--", "-"],
            input=raw, capture_output=True, check=True,
        ).stdout
        sha = digest(data)
        files[ROOT / "objects" / (sha + ".webp")] = data
        return {"sha256": sha, "bytes": len(data)}

    entries = []
    for record in ledger:
        site = record["id"]
        surface = site == "surveyor"
        header = {
            "schemaVersion": 1,
            "sources": ["apolloSurveyorPhoto"] if surface else ["lrocSites"],
            "credit": "NASA / Alan Bean" if surface else "NASA/GSFC/Intuitive Machines",
            "licence": ("NASA educational use, https://www.nasa.gov/nasa-brand-center/images-and-media/"
                        if surface else "Educational use with credit, https://lroc.im-ldi.com/about/terms"),
            "accessed": "2027-01-02",
            "changes": "Lossless WebP encoding of decoded images at original dimensions. Separate overlays.",
            "id": site, "frame": record["frame"], "date": record["date"],
            "width": 1041 if surface else 1000, "height": 1041 if surface else 562,
            "metresPerPixel": None if surface else 0.5,
            "image": photo(record["image"]),
            "layers": [{"label": item["label"], **photo(item)} for item in record["layers"]],
        }
        data = pack(header)
        name = site + ".json"
        files[ROOT / RELEASE / name] = data
        entries.append({"id": site, "file": name, "bytes": len(data), "sha256": digest(data)})
    files[ROOT / RELEASE / "manifest.json"] = pack({
        "schemaVersion": 1, "source": "universe", "release": RELEASE, "datasets": entries,
    })
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    files = build(args.archive)
    for path, data in files.items():
        if args.build and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise SystemExit(f"Different bytes at {path}")
    print(f"{len(files)} files, {sum(map(len, files.values())):,} bytes")
