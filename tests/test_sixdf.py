"""The 6dFGS south tiles of 1.5.0, and the DESI tile indexes that point at 1.3.0, offline."""

import hashlib
import json
import unittest

from scripts import sixdf, tiles

# The catalogue's first row, as published.
ROW = ("g0000026-232205  00 00  2.58  -23 22  4.9  1   1 16.64   1 15.35  1  0   19966  45 126  4"
       "   48.04 -77.79 0.06  8      2         1    0007m230VRredz2 758")


class SixdfTests(unittest.TestCase):
    def test_reads_position_and_redshift(self):
        [(target, z, ra, dec)] = sixdf.parse("# header\n" + ROW + "\n")
        self.assertEqual(target, 2)
        self.assertAlmostEqual(z, 19966 / 299792.458)
        self.assertAlmostEqual(ra, 2.58 / 240)
        self.assertAlmostEqual(dec, -(23 + 22 / 60 + 4.9 / 3600))

    def test_negative_zero_degrees_keeps_its_sign(self):
        row = ROW.replace("-23 22  4.9", "-00 30  0.0")
        [(_, _, _, dec)] = sixdf.parse(row)
        self.assertAlmostEqual(dec, -0.5)

    def test_leaves_out_unreliable_redshifts(self):
        self.assertEqual(list(sixdf.parse(ROW.replace(" 126  4 ", " 126  6 "))), [])
        self.assertEqual(len(list(sixdf.parse(ROW.replace(" 126  4 ", " 126  9 ")))), 1)

    def test_a_galaxy_desi_measured_stays_desis(self):
        grid = sixdf.Grid([(0.05, 10.0, -1.0), (0.10, 359.9995, 0.0)])
        self.assertTrue(grid.near(0.051, 10.0 + 3 / 3600, -1.0))
        self.assertFalse(grid.near(0.051, 10.0 + 7 / 3600, -1.0))
        self.assertFalse(grid.near(0.06, 10.0, -1.0))
        # Across 0h of right ascension.
        self.assertTrue(grid.near(0.10, 0.0005, 0.0))
        kept, matched = sixdf.rows([(1, 0.05, 10.0, -1.0), (2, 0.05, 20.0, -1.0)], grid)
        self.assertEqual((len(kept), matched), (1, 1))
        self.assertEqual(kept[0][1], "6dFGS:2")

    def test_saved_release(self):
        manifest = json.loads((sixdf.RELEASE / "manifest.json").read_bytes())
        base = json.loads((sixdf.BASE / "manifest.json").read_bytes())
        self.assertEqual(manifest["release"], sixdf.VERSION)
        self.assertEqual([e["id"] for e in manifest["datasets"][:len(base["datasets"])]],
                         [e["id"] for e in base["datasets"]])
        for entry in manifest["datasets"]:
            body = (sixdf.RELEASE / entry["file"]).read_bytes()
            self.assertEqual(len(body), entry["bytes"])
            self.assertEqual(hashlib.sha256(body).hexdigest(), entry["sha256"])
            self.assertLessEqual(entry["bytes"], 1024 * 1024)
        # The DESI indexes point at 1.3.0's files, whose bytes they pin; none is copied.
        self.assertFalse((sixdf.RELEASE / "tiles").exists())
        home = sixdf.RELEASES / sixdf.TILE_HOME
        for depth in range(len(tiles.DIVISORS)):
            index = json.loads((sixdf.RELEASE / f"tiles-{depth}.json").read_bytes())
            self.assertEqual(index.pop("release"), sixdf.TILE_HOME)
            self.assertEqual(index, json.loads((home / f"tiles-{depth}.json").read_bytes()))
        listed, total = set(), 0
        for depth in range(len(tiles.DIVISORS)):
            index = json.loads((sixdf.RELEASE / f"south-{depth}.json").read_bytes())
            self.assertEqual(index["kinds"], list(sixdf.KINDS))
            self.assertEqual(index["encoding"], tiles.ENCODING)
            self.assertEqual(sum(c[1] for c in index["chunks"]), index["totals"][0])
            total += index["totals"][0]
            for key, count, digest in index["chunks"]:
                body = (sixdf.RELEASE / f"south/{depth}/{key}.bin").read_bytes()
                self.assertEqual(len(body), 6 * count)
                self.assertEqual(hashlib.sha256(body).hexdigest(), digest)
                listed.add(f"south/{depth}/{key}.bin")
        on_disk = {str(p.relative_to(sixdf.RELEASE)) for p in (sixdf.RELEASE / "south").rglob("*")
                   if p.is_file()}
        self.assertEqual(on_disk, listed)
        # 124,647 reliable redshifts, 8,196 also DESI's, the rest from z 0.01, built 2026-12-21.
        self.assertEqual(total, 112565)


if __name__ == "__main__":
    unittest.main()
