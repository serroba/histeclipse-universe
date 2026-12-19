"""Offline checks against the versioned sample, including spatial and redshift seams."""
from collections import Counter
import hashlib
import json
import unittest

from scripts import desi


def read(name):
    return json.loads((desi.RELEASE / (name + ".json")).read_bytes())


class SurveyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = read("survey")
        cls.tiles = [read(t["id"]) for t in cls.index["tiles"]]
        cls.rows = [row for tile in cls.tiles for row in tile["rows"]]

    def test_release_reconstructs_from_detail(self):
        files = desi.build(sorted(self.rows, key=desi.rank))
        self.assertEqual(len(files), 18)
        self.assertEqual(set(files), {p.name for p in desi.RELEASE.iterdir()})
        for name, body in files.items():
            self.assertEqual(body, (desi.RELEASE / name).read_bytes(), name)
            self.assertLessEqual(len(body), 65536 if name == "manifest.json" else 512 * 1024)
        # Anchor all four values and the deterministic ordering independently of the manifest.
        self.assertEqual(hashlib.sha256(files["manifest.json"]).hexdigest(),
                         "38e58994c5e2d62f4ed10b5d11fb3674148c15395d8d2d9103c04468dfa0af75")

    def test_partition(self):
        self.assertEqual(self.index["total"], 46207)
        self.assertEqual(len({row[0] for row in self.rows}), 46207)
        self.assertEqual(len(self.rows), 46207)
        self.assertEqual(desi.tile(130, 0.1), (0, 0))
        self.assertEqual(desi.tile(149.99999, 0.1999999), (0, 0))
        self.assertEqual(desi.tile(150, 0.2), (1, 1))
        self.assertEqual(desi.tile(210, 0.3), (4, 2))
        for tile, entry in zip(self.tiles, self.index["tiles"], strict=True):
            self.assertEqual(len(tile["rows"]), entry["count"])
            self.assertLessEqual(len(tile["rows"]), 6000)
            for identifier, ra, dec, z in tile["rows"]:
                self.assertRegex(identifier, r"^[0-9]{17}$")
                self.assertTrue(130 <= ra < 230 and -5 <= dec < 5 and 0.1 <= z < 0.4)
                self.assertEqual(desi.tile(ra, z), (entry["sky"], entry["depth"]))

    def test_sample_distribution(self):
        self.assertEqual(len(self.index["rows"]), 4096)
        # Check the joint sky × depth distribution and declination across the thin strip.
        for group in (lambda r: desi.tile(r[1], r[3]), lambda r: int(r[2] + 5)):
            population = Counter(map(group, self.rows))
            for count in (2048, 4096):
                overview = Counter(map(group, self.index["rows"][:count]))
                self.assertEqual(set(population), set(overview))
                for key, total in population.items():
                    self.assertLess(abs(overview[key] / count - total / len(self.rows)), 0.025)

    def test_mismatched_input(self):
        with self.assertRaisesRegex(ValueError, "Expected the exact"):
            desi.extract(desi.RELEASE / "manifest.json")
