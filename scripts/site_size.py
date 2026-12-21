"""Measure checked-out Pages files against the precise PR base without a second checkout."""

import argparse
from pathlib import Path
import re
import subprocess

from scripts.pages_report import Site, compare, measure


def baseline(sha: str) -> Site:
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Expected a full base commit SHA")
    tree = subprocess.check_output(["git", "ls-tree", "-rlz", sha + ":docs"])
    site = Site()
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        header, name = entry.split(b"\t", 1)
        mode, kind, _, size = header.split()
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError("Expected regular files in the base site")
        site.add(Path(name.decode("utf-8", errors="replace")), int(size))
    return site


BUDGET = 250_000_000


def check(proposed: Site, disk_bytes: int, base: Site | None) -> int:
    # Preserve the original strict du -sb limit, including directory metadata.
    if disk_bytes < proposed.total:
        raise ValueError("Disk measurement smaller than the published files")
    if base is not None:
        compare(base, proposed, BUDGET, overhead=disk_bytes - proposed.total + 1)
    print(f"{proposed.count:,} files, {proposed.total:,} bytes. Including directories: {disk_bytes:,} bytes.")
    if not proposed.count or disk_bytes >= BUDGET:
        print("::error::Empty site or Universe storage budget exceeded")
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base")
    parser.add_argument("--disk-bytes", required=True, type=int)
    args = parser.parse_args()
    base = baseline(args.base) if args.base is not None else None
    raise SystemExit(check(measure(Path("docs")), args.disk_bytes, base))
