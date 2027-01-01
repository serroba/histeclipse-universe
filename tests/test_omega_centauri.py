"""The stars of clusters-1.0.0: how one is chosen, placed in depth and packed, and what the published
files hold, offline."""

import hashlib
import json
from math import hypot, inf, nan
import struct
import unittest

from scripts import omega_centauri as cluster

CENTRE = cluster.CENTRE


def row(star=1, east=10.0, north=-20.0, measured="hubble", motion=(0.6, -0.3), blue=18.0, red=17.0):
    """A star of the catalogue, so many arcseconds from the centre."""
    return (star, CENTRE[0] + east / cluster.cos(cluster.radians(CENTRE[1])) / 3600,
            CENTRE[1] + north / 3600, measured, motion, blue, red)


def table(columns, rows):
    """A FITS file of one table of numbers."""
    def header(cards):
        text = "".join(card.ljust(80) for card in [*cards, "END"])
        return text.ljust(-(-len(text) // 2880) * 2880).encode()
    cards = ["XTENSION= 'BINTABLE'", f"NAXIS1  = {8 * len(columns)}", f"NAXIS2  = {len(rows)} / rows",
             f"TFIELDS = {len(columns)}"]
    for index, (name, form) in enumerate(columns, 1):
        cards += [f"TTYPE{index}  = '{name:8}'", f"TFORM{index}  = '{form:8}'"]
    layout = ">" + "".join("d" if form == "D" else "q" for _, form in columns)
    return header(["SIMPLE  = T"]) + header(cards) + b"".join(struct.pack(layout, *values) for values in rows)


class CatalogueTests(unittest.TestCase):
    def test_reads_columns_by_name(self):
        read = cluster.Table(table([("ID", "K"), ("RA", "D")], [(7, 201.5), (999999, 201.75)]))
        self.assertEqual(read.column("ID"), [7, 999999])
        self.assertEqual(read.column("RA"), [201.5, 201.75])

    def test_a_cut_header_is_refused(self):
        with self.assertRaises(ValueError):
            cluster.Table(table([("ID", "K")], [])[:3000])


class DepthTests(unittest.TestCase):
    def setUp(self):
        self.depth = cluster.Depth()

    def test_half_lie_before_the_centre_and_half_behind(self):
        self.assertAlmostEqual(self.depth.place(50, 0.25), -self.depth.place(50, 0.75))
        self.assertAlmostEqual(self.depth.place(50, 0.5), 0)

    def test_share_undoes_place(self):
        for radius, draw in ((0, 0.6), (100, 0.75), (250, 0.95)):
            deep = self.depth.place(radius, draw) / hypot(cluster.SCALE, radius)
            self.assertAlmostEqual(self.depth.share(deep), 2 * draw - 1, places=3)

    def test_finds_how_stars_thin_out(self):
        # As many in each ring as the model has, out to where the counts stop.
        inside = lambda r: 1 - (1 + (r / 200)**2)**-1.0
        radii = [ring + 0.5 for ring in range(cluster.REACH)
                 for _ in range(round(200_000 * (inside(ring + 1) - inside(ring))))]
        scale, slope = cluster.thinning(radii)
        self.assertAlmostEqual(scale, 200, delta=10)
        self.assertAlmostEqual(slope, 2, delta=0.1)


class ChosenTests(unittest.TestCase):
    def setUp(self):
        self.depth = cluster.Depth()

    def kept(self, **changes):
        # Forty stars alike but for their number: some fall outside the ball by depth, most do not.
        return cluster.chosen([row(star=star, **changes) for star in range(40)], self.depth)

    def test_places_as_measured_and_depth_within_the_ball(self):
        stars = self.kept()
        self.assertGreater(len(stars), 25)
        for star in stars:
            self.assertAlmostEqual(star["at"][0], 10, places=5)
            self.assertAlmostEqual(star["at"][1], -20, places=5)
            self.assertLess(hypot(*star["at"]), cluster.REACH)
        self.assertEqual(stars, self.kept())

    def test_leaves_out_passers_by_and_what_was_not_measured(self):
        for change in ({"motion": (3.3, 6.7)}, {"measured": None}, {"red": nan}, {"east": 270.0}):
            self.assertEqual(self.kept(**change), [])
        fast = cluster.chosen([row(star=star) for star in cluster.FAST], self.depth)
        self.assertEqual(fast, [])

    def test_faint_stars_only_close_to_the_centre(self):
        self.assertEqual(self.kept(red=22.0), [])
        for star in self.kept(red=22.0, east=1.0, north=1.0):
            self.assertLess(hypot(*star["at"]), cluster.CORE)

    def test_ten_bytes(self):
        star = {"at": (265.0, -265.0, 0.0), "motion": (0.6, -0.3), "light": 17.0, "colour": 1.0}
        self.assertEqual(cluster.STAR.unpack(cluster.pack(star)), (32767, -32767, 0, 20, -10, 126, 80))
        self.assertEqual(cluster.pack({**star, "colour": None})[9], cluster.NO_COLOUR)


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((cluster.RELEASE / "manifest.json").read_bytes())
        cls.payload = (cluster.RELEASE / "omega-centauri.json").read_bytes()
        cls.index = json.loads(cls.payload)
        cls.body = (cluster.RELEASE / cls.index["file"]).read_bytes()
        cls.stars = list(cluster.STAR.iter_unpack(cls.body))

    def test_digests_lead_from_the_manifest_to_the_stars(self):
        (entry,) = self.manifest["datasets"]
        self.assertEqual(entry["bytes"], len(self.payload))
        self.assertEqual(entry["sha256"], hashlib.sha256(self.payload).hexdigest())
        self.assertEqual(self.index["bytes"], len(self.body))
        self.assertEqual(self.index["sha256"], hashlib.sha256(self.body).hexdigest())
        self.assertEqual(self.index["count"], len(self.stars))

    def test_every_star_is_in_the_ball_and_the_clusters_own(self):
        step = cluster.REACH / cluster.STEPS
        for x, y, z, east, north, light, _ in self.stars:
            bright = light / cluster.MAGNITUDE["per"] + cluster.MAGNITUDE["low"] < cluster.BRIGHT - 0.05
            self.assertLess(hypot(x, y, z) * step, (cluster.REACH if light <= 147 else cluster.CORE) + 0.1, bright)
            self.assertLess(hypot(east, north) * cluster.MOTION, cluster.FASTEST + 0.05)

    def test_the_ball_is_as_deep_as_it_is_wide(self):
        spread = [sum(star[axis]**2 for star in self.stars)**0.5 for axis in range(3)]
        for side in spread[:2]:
            self.assertAlmostEqual(spread[2] / side, 1, delta=0.03)
        self.assertAlmostEqual(sum(star[2] > 0 for star in self.stars) / len(self.stars), 0.5, delta=0.01)

    def test_the_first_stars_are_a_fair_sample(self):
        light = lambda stars: sum(star[5] for star in stars) / len(stars)
        self.assertAlmostEqual(light(self.stars[:5000]), light(self.stars), delta=1)


if __name__ == "__main__":
    unittest.main()
