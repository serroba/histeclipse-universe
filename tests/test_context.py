"""Offline release verification and fixed-band sampling tests for the wider DESI view."""

from bisect import bisect_right
from collections import Counter
import hashlib
import json
import unittest

from scripts import context, desi


class ContextTests(unittest.TestCase):
    def test_half_open_cuts_and_strip(self):
        self.assertEqual([context.band(145, 5, z) for z in context.EDGES],
                         [0, 1, 2, 3, 4, 5, None])
        self.assertIsNone(context.band(0, 0, 0.0099999))
        self.assertEqual(context.band(130, -5, 0.0999999), 2)
        self.assertIsNone(context.band(130, -5, 0.1))
        self.assertIsNone(context.band(229.999, 4.999, 0.3999999))
        self.assertEqual(context.band(230, 0, 0.1), 3)
        self.assertEqual(context.band(130, 5, 0.1), 3)
        self.assertEqual(context.band(130, -5.001, 0.1), 3)

    def test_reproducible_selection_and_precision(self):
        # Multiple batches, adjacent 64-bit IDs, repeated targets, and a masked galaxy.
        rows = [(39627854840859300 + i, z, i + 0.234567, -8.456789)
                for i, z in enumerate([0.0356789] * 5 + [0.25] * 5)]
        sample = rows + rows[:2] + [(42, 0.3, 150, 0)]
        limits = (1, 3, 1, 1, 2, 1)
        data = context.sample(sample, limits)
        self.assertEqual(context.sample(reversed(sample), limits), data)
        self.assertEqual(data["total"], 10)

        def rank(row):
            return hashlib.sha256(str(row[0]).encode("ascii")).digest()

        expected = sorted(rows[:5], key=rank)[:3] + sorted(rows[5:], key=rank)[:2]
        self.assertEqual(data["rows"], [
            [round(ra, 4), -8.4568, round(z, 6)] for _, z, ra, _ in expected
        ])

    def test_reject_mismatched_inputs(self):
        for cap in context.CHECKSUMS:
            with self.assertRaisesRegex(ValueError, cap):
                list(context.records(desi.RELEASE / "manifest.json", cap))

    def test_context_coverage(self):
        data = json.loads((context.RELEASE / "context.json").read_bytes())
        self.assertEqual(set(data), {"schemaVersion", "sources", "total", "rows", "local"})
        self.assertEqual(data["schemaVersion"], 1)
        self.assertEqual(data["sources"], ["desiDR1", "hecateV2"])
        self.assertEqual(data["total"], 3303659)
        self.assertEqual(set(data["local"]), {"total", "rows"})
        self.assertEqual(len(data["local"]["rows"]), 4096)
        self.assertEqual(data["local"]["total"], 14899)
        for ra, dec, distance in data["local"]["rows"]:
            self.assertTrue(0 <= ra <= 360 and -90 <= dec <= 90 and 1 <= distance < 44)
        rows = data["rows"]
        self.assertEqual(len(rows), 12288)
        self.assertEqual(len(set(map(tuple, rows))), len(rows))
        for ra, dec, z in rows:
            self.assertTrue(0 <= ra <= 360 and -90 <= dec <= 90 and 0.01 <= z <= 0.4)
            self.assertFalse(130 <= ra < 230 and -5 <= dec < 5 and z >= 0.1)
        bands = [bisect_right(context.EDGES, z) - 1 for _, _, z in rows]
        self.assertEqual(bands, sorted(bands))
        self.assertEqual(Counter(bands), dict(enumerate(context.LIMITS)))
        for band in set(bands):
            region = [ra for i, (ra, _, _) in zip(bands, rows) if i == band]
            self.assertTrue(any(ra < 60 or ra > 315 for ra in region))
            self.assertTrue(any(160 < ra < 220 for ra in region))

    def test_galaxy_and_quasar_boundary(self):
        values = (0.399999, 0.4, 0.79, 0.8, 0.800001, 3.499999, 3.5)
        rows = [(i, z, 160 + i, -3) for i, z in enumerate(values)]
        data = context.deep_sample(rows, rows)
        # This sightline is inside the strip, which stops at 0.4. Round after selection.
        self.assertEqual({ra for ra, _, _ in data["rows"]}, {161, 162})
        self.assertEqual({ra for ra, _, _ in data["quasars"]["rows"]}, {163, 164, 165})
        self.assertEqual(context.deep_sample(reversed(rows), reversed(rows)), data)

    def test_deep_catalogue(self):
        raw = (context.RELEASE / "deep.json").read_bytes()
        self.assertLessEqual(len(raw), 330000)
        deep = json.loads(raw)
        self.assertEqual(set(deep), {"schemaVersion", "sources", "total", "rows", "quasars"})
        self.assertEqual(deep["schemaVersion"], 1)
        self.assertEqual(deep["sources"], ["desiDR1"])
        self.assertEqual(set(deep["quasars"]), {"total", "rows"})
        for pop, count, total, low, high in [
            (deep, 4096, 1278805, 0.4, 0.8),
            (deep["quasars"], 8192, 1223391, 0.8, 3.5),
        ]:
            rows = pop["rows"]
            self.assertEqual(len(rows), count)
            self.assertEqual(pop["total"], total)
            self.assertEqual(len(set(map(tuple, rows))), count)
            for ra, dec, z in rows:
                self.assertTrue(0 <= ra <= 360 and -90 <= dec <= 90 and low <= z <= high)
            self.assertTrue(any(ra < 60 or ra > 315 for ra, _, _ in rows))
            self.assertTrue(any(160 < ra < 220 for ra, _, _ in rows))
        # Relative quasar depth counts agree with those in the two source files.
        frequencies = Counter(int(z) for _, _, z in deep["quasars"]["rows"])
        for k, n in enumerate((88660, 706723, 381187, 46821)):
            self.assertLess(abs(frequencies[k] / 8192 - n / 1223391), 0.015)

    def test_context_manifest_and_unchanged_detail(self):
        data = json.loads((context.RELEASE / "context.json").read_bytes())
        deep = json.loads((context.RELEASE / "deep.json").read_bytes())
        files = context.build(data, deep)
        self.assertEqual(set(files), {p.name for p in context.RELEASE.iterdir()})
        self.assertLessEqual(len(files["context.json"]), 550000)
        self.assertEqual(hashlib.sha256(files["context.json"]).hexdigest(),
                         "630ada20d94fa557e26a21d17349bb1cce938e5315409c1ed6b58529cc5be8a4")
        self.assertLessEqual(len(files["manifest.json"]), 65536)
        self.assertEqual(hashlib.sha256(files["manifest.json"]).hexdigest(),
                         "b0609b461cda4a1c13482f6b60c61f44ba8c0304e7249f6d16df9326307b94fd")
        for name, content in files.items():
            self.assertEqual((context.RELEASE / name).read_bytes(), content, name)
            if name not in ("context.json", "deep.json", "manifest.json"):
                self.assertEqual(content, (desi.RELEASE / name).read_bytes(), name)
