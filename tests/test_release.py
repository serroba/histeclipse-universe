"""Check both files on disk and the underlying cosmological calculations."""

import hashlib
import json
import math
import unittest

from scripts import build_release as release


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = (release.RELEASE / "landmarks.json").read_bytes()
        cls.dataset = json.loads(cls.payload)
        cls.records = cls.dataset["records"]

    def test_saved_release_rebuilds_offline(self):
        built = release.build()
        self.assertEqual(set(built), {"landmarks.json", "manifest.json"})
        for name, body in built.items():
            self.assertEqual(body, (release.RELEASE / name).read_bytes())

    def test_release_identity_and_size(self):
        manifest = (release.RELEASE / "manifest.json").read_bytes()
        self.assertLessEqual(len(manifest) + len(self.payload), 8192)
        self.assertEqual(json.loads(manifest), {
            "schemaVersion": 1,
            "source": "universe",
            "release": "1.0.1",
            "datasets": [{
                "id": "landmarks",
                "file": "landmarks.json",
                "bytes": len(self.payload),
                "sha256": hashlib.sha256(self.payload).hexdigest(),
            }],
        })

    def test_provenance_and_ids(self):
        self.assertEqual(self.dataset["schemaVersion"], 1)
        for key in ("credit", "licence", "changes", "units", "model", "accessed"):
            self.assertTrue(self.dataset[key].strip())
        self.assertEqual(len(set(self.dataset["sources"])), 7)
        for key in self.dataset["sources"]:
            self.assertIn(f"]({key})", self.dataset["credit"])
        self.assertEqual(len(self.records), 5)
        self.assertEqual(len({row["id"] for row in self.records}), 5)
        for row in self.records:
            self.assertRegex(row["id"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
            self.assertRegex(row["reference"], r"^https://(arxiv\.org/abs|doi\.org)/")

    def test_distances_and_times(self):
        # Independent check in redshift coordinates with midpoint integration.
        # The release itself uses Simpson integration over the scale factor.
        for row in self.records:
            z = row["redshift"]
            steps = 4096
            dz = z / steps
            travel = distance = 0
            for i in range(steps):
                x = 1 + dz * (i + 0.5)
                dl = dz * (977.79222 / 67.66) / math.sqrt(
                    0.6888086 + 0.3111 * x**3 + 0.0000914 * x**4
                )
                distance += dl
                travel += dl / x
            with self.subTest(id=row["id"]):
                self.assertAlmostEqual(row["lookbackGyr"], travel, delta=0.00051)
                self.assertAlmostEqual(row["comovingGly"], distance, delta=0.00051)
                self.assertAlmostEqual(row["emissionGly"], distance / (1 + z), delta=0.00051)
                self.assertAlmostEqual(row["ageGyr"], 13.785924 - travel, delta=0.00051)

    def test_early_galaxy(self):
        early = max(self.records, key=lambda row: row["redshift"])
        self.assertEqual(early["name"], "JADES-GS-z14-0")
        self.assertEqual(early["redshift"], 14.1793)
        self.assertAlmostEqual(early["ageGyr"], 0.29, places=2)
        self.assertAlmostEqual(early["comovingGly"], 33.7, places=1)
        self.assertAlmostEqual(early["emissionGly"], 2.2, places=1)
