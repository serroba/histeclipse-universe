"""The same scale and alignment for each site's image and its overlays."""
import json
from pathlib import Path
import unittest

from scripts.apollo import ROOT, RELEASE, digest


class ApolloTest(unittest.TestCase):
    def test_published_frames(self):
        ledger = json.loads((Path(__file__).parents[1] / "scripts/apollo.json").read_bytes())
        directory = ROOT / RELEASE
        manifest = json.loads((directory / "manifest.json").read_bytes())
        self.assertEqual((manifest["release"], manifest["source"]), (RELEASE, "universe"))
        self.assertEqual([entry["id"] for entry in manifest["datasets"]],
                         ["apollo-11", "apollo-12", "apollo-14", "apollo-15",
                          "apollo-16", "apollo-17", "surveyor"])
        for entry, source in zip(manifest["datasets"], ledger, strict=True):
            self.assertEqual(entry["file"], source["id"] + ".json")
            raw = (directory / entry["file"]).read_bytes()
            self.assertEqual((entry["bytes"], entry["sha256"]), (len(raw), digest(raw)))
            frame = json.loads(raw)
            for field in ["id", "frame", "date"]:
                self.assertEqual(frame[field], source[field])
            surface = entry["id"] == "surveyor"
            self.assertEqual(frame["metresPerPixel"], None if surface else 0.5)
            self.assertEqual(frame["credit"], "NASA / Alan Bean" if surface
                             else "NASA/GSFC/Intuitive Machines")
            self.assertEqual([layer["label"] for layer in frame["layers"]],
                             [layer["label"] for layer in source["layers"]])
            for obj in [frame["image"], *frame["layers"]]:
                data = (ROOT / "objects" / (obj["sha256"] + ".webp")).read_bytes()
                self.assertEqual((len(data), digest(data)), (obj["bytes"], obj["sha256"]))
                self.assertLessEqual(len(data), 1048576)
                self.assertEqual(data[8:16], b"WEBPVP8L")
                size = int.from_bytes(data[21:25], "little")
                self.assertEqual((1 + (size & 16383), 1 + ((size >> 14) & 16383)),
                                 (frame["width"], frame["height"]))
