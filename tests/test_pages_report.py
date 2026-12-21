import io
import os
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.site_size import baseline
from scripts.pages_report import Site, compare, measure


class ReportTests(unittest.TestCase):
    def render(self, base, proposed, **options):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as log:
            summary = Path(tmp) / "summary"
            with patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(summary)):
                compare(base, proposed, 100, **options)
            return summary.read_text(), log.getvalue()

    def test_growth_deletion_and_unchanged(self):
        old, new = Site(), Site()
        old.add(Path("data/old/a"), 60)
        new.add(Path("data/new/b"), 90)
        new.add(Path("empty"), 0)
        text, log = self.render(old, new, warning=80)
        self.assertIn("90 bytes (+30)", text)
        self.assertIn("| Files | 1 | 2 | +1 |", text)
        self.assertIn("| `data/old/` | 60 | 0 | -60 |", text)
        self.assertIn("::warning", log)
        self.assertIn("60 bytes (-30)", self.render(new, old)[0])
        self.assertIn("60 bytes (0)", self.render(old, old)[0])

    def test_boundary_and_overage(self):
        site = Site()
        site.add(Path("index.html"), 100)
        text, log = self.render(site, site)
        self.assertIn("0 bytes free", text)
        self.assertIn("::notice", log)
        text, log = self.render(site, site, overhead=2)
        self.assertIn("2 bytes over", text)
        self.assertIn("::error", log)
        with self.assertRaises(ValueError):
            self.render(Site(), site)

    def test_small_deleted_group_and_hostile_name(self):
        old, new = Site(), Site()
        for i in range(8):
            for site in (old, new):
                site.add(Path(f"releases/{i}/x"), 10)
        old.add(Path("bad|name\n::error::/x"), 1)
        text, log = self.render(old, new)
        self.assertIn("-1 |", text)
        self.assertNotIn("::error::", log)
        self.assertEqual(text.count("`releases/"), 5)

    def test_measures_files_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "nested").mkdir()
            (root / "nested/data").write_bytes(b"123")
            (root / ".nojekyll").touch()
            site = measure(root)
            self.assertEqual((site.count, site.total), (2, 3))
            (root / "shortcut").symlink_to(root / "nested/data")
            with self.assertRaises(ValueError):
                measure(root)


class BaseTests(unittest.TestCase):
    @patch("scripts.site_size.subprocess.check_output")
    def test_exact_revision_and_unusual_paths(self, command):
        command.return_value = (b"100644 blob abc  15\tindex.html\0"
                                b"100644 blob def  12\treleases/1.0.0/a\nb\0")
        site = baseline("a" * 40)
        command.assert_called_once_with(["git", "ls-tree", "-rlz", "a" * 40 + ":docs"])
        self.assertEqual((site.count, site.total), (2, 27))
        self.assertEqual(site.folders["releases/1.0.0/"], 12)
        command.return_value = b"120000 blob abc 3\tlink\0"
        with self.assertRaises(ValueError):
            baseline("b" * 40)
        with self.assertRaises(ValueError):
            baseline("HEAD")

    @patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""})
    def test_strict_universe_limit_includes_directories(self):
        from scripts.site_size import BUDGET, check

        site = Site()
        site.add(Path("item"), BUDGET - 1000)
        with redirect_stdout(io.StringIO()) as log:
            self.assertEqual(check(site, BUDGET - 1, site), 0)
            self.assertIn("0 bytes free", log.getvalue())
            self.assertIn("1,000 B.", log.getvalue())
            self.assertEqual(check(site, BUDGET, site), 1)
            self.assertEqual(check(site, BUDGET, None), 1)
            with self.assertRaises(ValueError):
                check(site, 10, site)
