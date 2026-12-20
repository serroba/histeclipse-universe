"""The 1.4.0 landmarks: 1.3.0 carried byte for byte, the earliest galaxies added, offline."""

import json
import unittest

from scripts import build_release as first
from scripts import landmarks


class LandmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = landmarks.build()
        cls.data = json.loads(cls.files["landmarks.json"])

    def test_saved_release_rebuilds_offline(self):
        saved = {
            p.relative_to(landmarks.RELEASE).as_posix()
            for p in landmarks.RELEASE.rglob("*")
            if p.is_file()
        }
        self.assertEqual(saved, set(self.files))
        for name, body in self.files.items():
            self.assertEqual(body, (landmarks.RELEASE / name).read_bytes(), name)

    def test_only_landmarks_and_manifest_change(self):
        for name, body in self.files.items():
            if name in {"landmarks.json", "manifest.json"}:
                continue
            self.assertEqual(body, (landmarks.BASE / name).read_bytes(), name)
        manifest = json.loads(self.files["manifest.json"])
        base = json.loads((landmarks.BASE / "manifest.json").read_bytes())
        self.assertEqual(manifest["release"], "1.4.0")
        changed = [a["id"] for a, b in zip(manifest["datasets"], base["datasets"], strict=True)
                   if a != b]
        self.assertEqual(changed, ["landmarks"])

    def test_the_five_first_landmarks_stay_as_they_were(self):
        before = json.loads((first.RELEASE / "landmarks.json").read_bytes())["records"]
        self.assertEqual(self.data["records"][:5], before)

    def test_every_landmark_is_unique_cited_and_older_light_is_younger_universe(self):
        records = self.data["records"]
        self.assertEqual(len({r["id"] for r in records}), len(records))
        self.assertEqual(len(records), 5 + len(landmarks.EARLIEST))
        for row in landmarks.EARLIEST:
            self.assertIn(row[0], self.data["sources"])
            self.assertIn(f"]({row[0]})", self.data["credit"])
            self.assertTrue(row[4].startswith("https://"))
        for r in records:
            # Light from higher redshift left a younger universe.
            younger = [o for o in records if o["redshift"] > r["redshift"]]
            self.assertTrue(all(o["ageGyr"] <= r["ageGyr"] for o in younger), r["id"])
            self.assertAlmostEqual(r["ageGyr"] + r["lookbackGyr"], 13.79, delta=0.02)


if __name__ == "__main__":
    unittest.main()
