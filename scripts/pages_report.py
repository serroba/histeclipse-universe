"""Compare uncompressed Pages files. Keep this formatter aligned across the three sites."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import os
from pathlib import Path
import re


@dataclass
class Site:
    count: int = 0
    folders: Counter[str] = field(default_factory=Counter)

    @property
    def total(self) -> int:
        return sum(self.folders.values())

    def add(self, path: Path, size: int) -> None:
        self.count += 1
        # Show individual datasets and retained releases instead of one giant parent.
        depth = 2 if path.parts[0] in {"data", "textures", "releases"} else 1
        folder = "/".join(path.parts[:min(depth, len(path.parts) - 1)])
        self.folders[folder + "/" if folder else "(root)"] += size


def measure(root: Path) -> Site:
    site = Site()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("Unexpected symlink in Pages directory")
        if path.is_file():
            site.add(path.relative_to(root), path.stat().st_size)
    return site


def label(key: str) -> str:
    # Folder names come from untrusted PRs. Keep Markdown and workflow commands inert.
    return re.sub(r"[^a-zA-Z0-9._/ ()-]", "?", key)[:120]


def signed(value: int) -> str:
    return f"{value:+,}" if value else "0"


def compare(base: Site, proposed: Site, budget: int, *, warning: int | None = None,
            overhead: int = 0, same_inputs: bool = False) -> None:
    """Report before enforcing the limit, including when there is no room left."""
    if not base.count:
        raise ValueError("No files in the base site. Cannot measure growth.")
    delta = proposed.total - base.total
    free = budget - proposed.total - overhead
    level = "notice"
    if not proposed.count or free < 0:
        level = "error"
    elif warning is not None and proposed.total > warning:
        level = "warning"
    space = f"{free:,} bytes free" if free >= 0 else f"{-free:,} bytes over"
    headline = (f"{proposed.total:,} bytes ({signed(delta)}) across {proposed.count:,} files"
                f" · {space}")
    lines = [
        "## Pages storage",
        f"**{headline}**",
        "",
        "| Measure | Base | Proposed merge | Change |",
        "| --- | ---: | ---: | ---: |",
        f"| Uncompressed bytes | {base.total:,} | {proposed.total:,} | {signed(delta)} |",
        f"| Files | {base.count:,} | {proposed.count:,} | {signed(proposed.count - base.count)} |",
        "",
        f"Budget **{budget:,} bytes**." + (f" Warning above {warning:,} bytes." if warning else ""),
    ]
    if overhead:
        lines.append(f"Headroom reserves {overhead:,} bytes for directories and the strict upper bound.")
    if same_inputs:
        lines.append("No viewer inputs changed. Both columns use the same build.")
    if not proposed.count:
        lines.append("**Empty or missing proposed site.**")
    lines.extend(["", "### Largest folders and biggest changes", "",
                  "| Folder | Base bytes | Proposed bytes | Change |",
                  "| --- | ---: | ---: | ---: |"])
    folders = base.folders.keys() | proposed.folders.keys()
    changes = {key: proposed.folders[key] - base.folders[key] for key in folders}
    largest = sorted(proposed.folders, key=lambda k: (-proposed.folders[k], k))[:5]
    moved = sorted((k for k in folders if changes[k]), key=lambda k: (-abs(changes[k]), k))[:5]
    for key in dict.fromkeys(largest + moved):
        lines.append(f"| `{label(key)}` | {base.folders[key]:,} | {proposed.folders[key]:,} | {signed(changes[key])} |")
    lines.extend(["", "Published files only. Git history, bandwidth and billing are separate.", ""])
    report = "\n".join(lines)
    print(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a", encoding="utf-8") as output:
            output.write(report)
        print(f"::{level} title=Pages storage::{headline}")
