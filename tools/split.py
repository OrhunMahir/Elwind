"""Fixed-seed split of bench/dev into tune (60%) / val (20%) / test (20%, locked).

Creates bench/splits/tune and bench/splits/val with symlinks to the dev repos and their labels, so
organizers/score.py can be pointed at a split with --bench bench/splits/val.

The test split is never written into the repo. Only the judge writes it, to the locked folder outside the
repo (tools/locked.py: <folder of the main checkout>/locked-test, or ELWIND_LOCKED_TEST):
    ELWIND_JUDGE=1 python3 tools/split.py --judge
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import locked  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--judge", action="store_true", help="also write the locked test split (needs ELWIND_JUDGE=1)")
a = ap.parse_args()
if a.judge and not locked.judge_ok(True):
    locked.refuse("--judge without ELWIND_JUDGE=1")


def write(d: Path, listing: Path, items):
    d.mkdir(parents=True, exist_ok=True)
    for r in items:
        for src in (locked.DEV / r, locked.DEV / f"{r}.labels.json"):
            link = d / src.name
            if not link.exists():
                link.symlink_to(src)
    listing.write_text("\n".join(sorted(items)) + "\n")


for name, items in locked.splits().items():
    if name == "test":
        if a.judge:
            write(locked.LOCKED / "test", locked.LOCKED / "test.txt", items)
            print(name, len(items), "->", locked.LOCKED)
        else:
            print(name, len(items), "(locked, not written)")
        continue
    write(locked.SPLITS / name, locked.SPLITS / f"{name}.txt", items)
    print(name, len(items))

stale = [p for p in (locked.SPLITS / "test", locked.SPLITS / "test.txt") if p.exists() or p.is_symlink()]
if stale:
    print(f"WARNING: {', '.join(map(str, stale))} still exist. The test split is locked: move them to "
          f"{locked.LOCKED} (see docs/TEAM.md) and do not score them.", file=sys.stderr)
