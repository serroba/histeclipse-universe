"""Offline tests for the HECATEv2 context and its reproducible selection."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import context, desi, hecate


class HecateTests(unittest.TestCase):
    def test_range_rounding_and_named_galaxies(self):
        rows = [
            (1, 20, 30, 0.91626811),  # Repeated fiducial distance below the lower cut.
            (2, 12.123456, -30.654321, 1.0),
            (3, 359.999999, 11.0, 43.99989),
            (4, 21, 31, 44.0),
            (47404, 202.469547, 47.195151, 8.6043),  # M51 already appears on the map.
        ]
        sample = hecate.sample(rows)
        self.assertEqual(sample["total"], 2)
        self.assertCountEqual(sample["rows"], [[12.1235, -30.6543, 1.0], [0, 11, 43.9999]])

    def test_nearest_kept_independently_of_catalogue_order(self):
        rows = [(i, i, i, i) for i in range(1, 44)]
        sample = hecate.sample(rows, limit=15)
        self.assertEqual(sample, hecate.sample(reversed(rows), limit=15))
        self.assertEqual(len(sample["rows"]), 15)
        self.assertEqual([*range(1, 10)], sorted(r[2] for r in sample["rows"] if r[2] < 10))

    def test_input_must_match_the_pinned_columns_and_data(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "query.tsv"
            path.write_text("# Server down\n")
            with self.assertRaisesRegex(ValueError, "columns"):
                hecate.build(path)
            path.write_text("PGC\tRAJ2000\tDEJ2000\tDist\n \tdeg\tdeg\tMpc\n--\n1\t1\t1\t1\n")
            with self.assertRaisesRegex(ValueError, "exact HECATEv2"):
                hecate.build(path)

    def test_published_sample_contains_positions_around_the_sky(self):
        local = json.loads((context.RELEASE / "context.json").read_bytes())["local"]
        self.assertEqual(local["total"], 14899)
        rows = local["rows"]
        self.assertEqual(len(rows), 4096)
        self.assertEqual(len(set(map(tuple, rows))), 4096)
        self.assertEqual(sum(d < 10 for _, _, d in rows), 1712)
        self.assertTrue(all(0 <= ra < 360 and -90 <= dec <= 90 and 1 <= d < 44
                            for ra, dec, d in rows))
        for page in (rows[:2048], rows[2048:]):
            self.assertEqual(len({(int(ra // 90), dec >= 0) for ra, dec, _ in page}), 8)
        self.assertEqual(hashlib.sha256(desi.encode(local)).hexdigest(),
                         "c02b2d8952709718d6ab4e137628590153b704b7f838e4b8059a0189d09b814d")
