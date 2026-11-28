"""Deterministic split of the external CredData holdout (outside the repo, never committed) into
heldout_dev (misses may be inspected) and heldout_blind (score only: never look at its misses or files).

python3 tools/heldout_split.py [../heldout-bench/bench_heldout]
-> <bench>/../splits/heldout_dev, <bench>/../splits/heldout_blind (symlinks)
Assignment: sha256(repo id) first byte even -> dev, odd -> blind.
"""
import hashlib
import sys
from pathlib import Path

src = Path(sys.argv[1] if len(sys.argv) > 1 else "../heldout-bench/bench_heldout").resolve()
out = src.parent / "splits"
counts = {"heldout_dev": 0, "heldout_blind": 0}
for lab in sorted(src.glob("*.labels.json")):
    repo = lab.name.removesuffix(".labels.json")
    name = "heldout_dev" if hashlib.sha256(repo.encode()).digest()[0] % 2 == 0 else "heldout_blind"
    d = out / name
    d.mkdir(parents=True, exist_ok=True)
    for p in (src / repo, lab):
        link = d / p.name
        if not link.exists():
            link.symlink_to(p)
    counts[name] += 1
print(counts, "->", out)
