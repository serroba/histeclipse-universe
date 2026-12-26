"""Check the close-ups' layers: what the manifest pins, the image it names, and the credit."""

import hashlib
import json
from pathlib import Path
import struct
import unittest

RELEASES = Path(__file__).resolve().parents[1] / "docs" / "releases"
RELEASE = RELEASES / "closeup-1.0.0"


def webp_size(data):
    """Width and height of a lossy WebP."""
    assert data[:4] == b"RIFF" and data[8:16] == b"WEBPVP8 "
    width, height = struct.unpack("<HH", data[26:30])
    return width & 0x3FFF, height & 0x3FFF


class CloseUpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((RELEASE / "manifest.json").read_bytes())
        cls.payload = (RELEASE / "stephans-quintet.json").read_bytes()
        cls.sheet = json.loads(cls.payload)

    def test_manifest_pins_the_only_dataset(self):
        self.assertEqual(self.manifest, {
            "schemaVersion": 1,
            "source": "universe",
            "release": "closeup-1.0.0",
            "datasets": [{
                "id": "stephans-quintet",
                "file": "stephans-quintet.json",
                "bytes": len(self.payload),
                "sha256": hashlib.sha256(self.payload).hexdigest(),
            }],
        })

    def test_image_is_named_by_its_digest(self):
        image = self.sheet["image"]
        data = (RELEASES / "objects" / f"{image['sha256']}.webp").read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), image["sha256"])
        self.assertEqual(len(data), image["bytes"])
        self.assertEqual(webp_size(data), (image["width"], image["height"]))

    def test_layers_lie_apart_in_the_image_and_within_the_picture(self):
        layers = self.sheet["layers"]
        self.assertEqual({layer["id"] for layer in layers}, {
            "ngc7317", "ngc7318a", "ngc7318b", "ngc7319", "ngc7320", "tail",
        })
        for i, a in enumerate(layers):
            self.assertLessEqual(a["x"] + a["width"], self.sheet["image"]["width"])
            self.assertLessEqual(a["y"] + a["height"], self.sheet["image"]["height"])
            self.assertLessEqual(a["left"] + a["width"], self.sheet["picture"]["width"])
            self.assertLessEqual(a["top"] + a["height"], self.sheet["picture"]["height"])
            for b in layers[:i]:
                self.assertTrue(
                    a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"]
                    or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"],
                    (a["id"], b["id"]),
                )

    def test_credit_licence_and_changes(self):
        self.assertIn("NASA, ESA, CSA, and STScI", self.sheet["credit"])
        self.assertIn("CC BY 4.0", self.sheet["licence"])
        self.assertIn("estimates", self.sheet["changes"])


class AndromedaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.release = RELEASES / "closeup-1.1.0"
        cls.payload = (cls.release / "andromeda.json").read_bytes()
        cls.maps = json.loads(cls.payload)

    def test_manifest_pins_both_datasets(self):
        manifest = json.loads((self.release / "manifest.json").read_bytes())
        self.assertEqual(manifest["release"], "closeup-1.1.0")
        self.assertEqual(manifest["source"], "universe")
        pinned = manifest["datasets"]
        self.assertEqual([entry["id"] for entry in pinned], ["andromeda", "stephans-quintet"])
        for entry in pinned:
            data = (self.release / entry["file"]).read_bytes()
            self.assertEqual(entry["bytes"], len(data))
            self.assertEqual(entry["sha256"], hashlib.sha256(data).hexdigest())

    def test_the_quintet_is_carried_unchanged(self):
        name = "stephans-quintet.json"
        self.assertEqual((self.release / name).read_bytes(), (RELEASE / name).read_bytes())

    def test_image_is_named_by_its_digest_and_holds_three_squares(self):
        image = self.maps["image"]
        data = (RELEASES / "objects" / f"{image['sha256']}.webp").read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), image["sha256"])
        self.assertEqual(len(data), image["bytes"])
        self.assertEqual(webp_size(data), (image["width"], image["height"]))
        side = image["height"]
        self.assertEqual(image["width"], 3 * side)
        placed = [(item["id"], item["x"]) for item in self.maps["maps"]]
        self.assertEqual(placed, [("old", 0), ("young", side), ("dust", 2 * side)])

    def test_the_bulge_has_a_share_for_each_width(self):
        bulge = self.maps["bulge"]
        self.assertEqual(len(bulge["sigmas"]), len(bulge["shares"]))
        self.assertGreater(min(bulge["shares"]), 0)

    def test_credit_licence_and_changes(self):
        for name in ("WISE", "GALEX", "ESA/Hubble & Digitized Sky Survey 2", "Davide De Martin"):
            self.assertIn(name, self.maps["credit"])
        self.assertIn("CC BY 4.0", self.maps["licence"])
        self.assertIn("non-profit", self.maps["licence"])
        self.assertIn("our choice", self.maps["changes"])


if __name__ == "__main__":
    unittest.main()
