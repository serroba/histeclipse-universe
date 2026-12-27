"""The bright stars of milkyway-1.0.0: how one is packed, and what the published files hold, offline."""

import hashlib
import json
from math import hypot
import struct
import unittest

from scripts import gaia


def row(**changes):
    return {
        "source_id": "1", "random_index": "7", "ra": "90", "dec": "0", "ref_epoch": "2017.5",
        "parallax": "0.95", "parallax_error": "0.02", "tentative_parallax_bias": "-0.05",
        "pmra": "1000", "pmdec": "-1000", "phot_g_mean_mag": "11", "bp_rp": "1.2", "ruwe": "1", **changes,
    }


class StarTests(unittest.TestCase):
    def test_distance_takes_the_bias_off(self):
        item = gaia.star(row())
        self.assertAlmostEqual(item["at"][1], 1000 * gaia.LY_PER_PC, places=6)
        self.assertAlmostEqual(item["absolute"], 1)

    def test_place_goes_back_to_2000(self):
        item = gaia.star(row())
        self.assertAlmostEqual((item["ra2000"] - 90) * 3600, -17.5, places=6)
        self.assertAlmostEqual(item["dec2000"] * 3600, 17.5, places=6)

    def test_a_star_outside_the_sample_is_refused(self):
        for change in ({"parallax": "0.2"}, {"parallax_error": "0.2"}, {"phot_g_mean_mag": "14"}):
            with self.assertRaises(ValueError):
                gaia.star(row(**change))

    def test_eight_bytes(self):
        x, y, z, light, colour = struct.unpack("<hhhBB", gaia.pack(gaia.star(row())))
        self.assertEqual((x, y, z), (0, round(3261.563777 / 10_000 * 32767), 0))
        self.assertEqual((light, colour), ((1 + 12) * 17, 88))
        self.assertEqual(gaia.pack(gaia.star(row(bp_rp="")))[7], gaia.NO_COLOUR)

    def test_same_star_needs_place_and_brightness(self):
        item = gaia.star(row())
        near = (item["ra2000"], item["dec2000"] + 1 / 3600, 11.3)
        self.assertEqual(gaia.same([item], [near]), [0])
        self.assertEqual(gaia.same([item], [(near[0], near[1] + 3 / 3600, 11.3)]), [])
        self.assertEqual(gaia.same([item], [(near[0], near[1], 6.0)]), [])
        self.assertEqual(gaia.same([item], [(item["ra2000"], item["dec2000"], 6.0)]), [0])


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((gaia.RELEASE / "manifest.json").read_bytes())
        cls.payload = (gaia.RELEASE / "stars.json").read_bytes()
        cls.index = json.loads(cls.payload)
        cls.parts = [(gaia.RELEASE / part["file"]).read_bytes() for part in cls.index["parts"]]
        cls.stars = [star for body in cls.parts for star in gaia.STAR.iter_unpack(body)]

    def test_manifest_pins_the_index(self):
        self.assertEqual(self.manifest, {
            "schemaVersion": 1, "source": "universe", "release": "milkyway-1.0.0",
            "datasets": [{"id": "stars", "file": "stars.json", "bytes": len(self.payload),
                          "sha256": hashlib.sha256(self.payload).hexdigest()}],
        })
        self.assertLess(len(self.payload), 1024 * 1024)

    def test_index_pins_every_part(self):
        for part, body in zip(self.index["parts"], self.parts, strict=True):
            self.assertEqual(part["sha256"], hashlib.sha256(body).hexdigest())
            self.assertEqual((part["bytes"], part["count"]), (len(body), len(body) // 8))
            self.assertLess(len(body), 1024 * 1024)
        self.assertEqual(self.index["count"], len(self.stars))
        self.assertEqual(len(self.stars), 249_775)

    def test_stars_lie_within_the_reach_and_are_bright(self):
        far = max(hypot(x, y, z) for x, y, z, _, _ in self.stars) / gaia.STEPS
        self.assertLess(far, 1.0001)
        self.assertGreater(far, 0.99)
        self.assertLessEqual(max(star[3] for star in self.stars), 255)

    def test_each_part_is_a_fair_sample(self):
        counts = [part["count"] for part in self.index["parts"]]
        self.assertLess(max(counts) - min(counts), 0.03 * max(counts))
        means = [sum(hypot(*star[:3]) for star in gaia.STAR.iter_unpack(body)) * 8 / len(body)
                 for body in self.parts]
        self.assertLess(max(means) - min(means), 0.01 * max(means))

    def test_hipparcos_stars_are_near_and_in_order(self):
        places = self.index["hipparcos"]
        self.assertEqual(places, sorted(set(places)))
        self.assertGreater(len(places), 500)
        self.assertLess(places[-1], self.index["count"])

    def test_credit_and_licence(self):
        self.assertIn("ESA/Gaia/DPAC", self.index["credit"])
        self.assertIn("Gaia Multilateral Agreement", self.index["credit"])
        self.assertEqual(self.index["licence"], "CC BY-NC 3.0 IGO")


if __name__ == "__main__":
    unittest.main()
