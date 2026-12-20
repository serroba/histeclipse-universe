"""Even thinning, encoding precision and tile indexes for the 1.3.0 sky tiles, offline."""

import hashlib
import json
from math import asin, degrees, exp, log
import unittest

from scripts import tiles


def decode(point):
    ra, sin_dec, ln_z = (value / tiles.STEPS for value in point)
    low, high = tiles.ENCODING["lnZ"]
    return 360 * ra, degrees(asin(2 * sin_dec - 1)), exp(low + ln_z * (high - low))


class TileTests(unittest.TestCase):
    def test_levels_thin_evenly_by_fixed_rank(self):
        counts = [0] * len(tiles.DIVISORS)
        for target in range(39627854840859300, 39627854840859300 + 40000):
            counts[tiles.level(target)] += 1
        self.assertEqual(tiles.level(42), tiles.level(42))
        # Expected shares 1/256, 3/256, 12/256, 48/256 and 192/256.
        for share, count in zip((1, 3, 12, 48, 192), counts, strict=True):
            self.assertAlmostEqual(count / 40000, share / 256, delta=0.006)

    def test_encoding_is_finer_than_a_pixel_across_the_range(self):
        for ra, dec, z in ((0, -90, 0.01), (359.99, 89.9, 3.5), (150.123, 2.345, 0.2345)):
            back = decode(tiles.encode(ra, dec, z))
            self.assertAlmostEqual(back[0], ra, delta=0.003)
            self.assertAlmostEqual(back[1], dec, delta=0.25 if abs(dec) > 89 else 0.003)
            self.assertLess(abs(log(back[2] / z)), 1e-4)
        self.assertEqual(tiles.encode(360, 0, 0.001)[::2], (65535, 0))

    def test_cells_split_each_axis_in_half_per_level(self):
        point = (0x8000, 0x4000, 0xFFFF)
        self.assertEqual(tiles.cell(point, 0), 0)
        self.assertEqual(tiles.cell(point, 1), 0b101)
        self.assertEqual(tiles.cell(point, 2), (0b10 << 4) | (0b01 << 2) | 0b11)

    def test_first_tracer_wins_and_out_of_range_redshifts_are_left_out(self):
        rows = [(0, 7, 0.2, 10, 1), (1, 7, 0.45, 10, 1), (3, 8, 3.6, 10, 1), (3, 9, 2.0, 200, -5)]
        cells, totals = tiles.tile(rows)
        kept = [sum(level) for level in zip(*totals, strict=True)]
        self.assertEqual(kept, [1, 0, 0, 1])
        files = tiles.release(cells, totals)
        for depth in range(len(tiles.DIVISORS)):
            index = json.loads(files[f"tiles-{depth}.json"])
            self.assertEqual(index["kinds"], list(tiles.KINDS))
            for key, *counts, digest in index["chunks"]:
                body = files[f"tiles/{depth}/{key}.bin"]
                self.assertEqual(len(body), 6 * sum(counts))
                self.assertEqual(hashlib.sha256(body).hexdigest(), digest)
        self.assertEqual(sum(len(json.loads(files[f"tiles-{d}.json"])["chunks"])
                             for d in range(5)), 2)

    def test_saved_release_matches_its_indexes(self):
        manifest = json.loads((tiles.RELEASE / "manifest.json").read_bytes())
        base = json.loads((tiles.BASE / "manifest.json").read_bytes())
        self.assertEqual(manifest["release"], tiles.VERSION)
        self.assertEqual(manifest["datasets"][:len(base["datasets"])], base["datasets"])
        for entry in manifest["datasets"]:
            body = (tiles.RELEASE / entry["file"]).read_bytes()
            self.assertEqual(len(body), entry["bytes"])
            self.assertEqual(hashlib.sha256(body).hexdigest(), entry["sha256"])
            self.assertLessEqual(entry["bytes"], 1024 * 1024)
        listed = set()
        totals = [0] * len(tiles.KINDS)
        for depth in range(len(tiles.DIVISORS)):
            index = json.loads((tiles.RELEASE / f"tiles-{depth}.json").read_bytes())
            self.assertEqual(index["encoding"], tiles.ENCODING)
            self.assertEqual([sum(c[1 + k] for c in index["chunks"]) for k in range(4)],
                             index["totals"])
            totals = [a + b for a, b in zip(totals, index["totals"], strict=True)]
            for key, *counts, digest in index["chunks"]:
                self.assertLess(key, 8 ** depth)
                path = f"tiles/{depth}/{key}.bin"
                body = (tiles.RELEASE / path).read_bytes()
                self.assertEqual(len(body), 6 * sum(counts))
                self.assertEqual(hashlib.sha256(body).hexdigest(), digest)
                listed.add(path)
        on_disk = {str(path.relative_to(tiles.RELEASE))
                   for path in (tiles.RELEASE / "tiles").rglob("*.bin")}
        self.assertEqual(on_disk, listed)
        # Every distinct target in DESI DR1's four clustering catalogues, measured 2026-12-20.
        self.assertEqual(totals, [3957865, 2095576, 2431321, 1223112])


if __name__ == "__main__":
    unittest.main()
