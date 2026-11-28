"""Fixed-seed split of bench/dev into tune (60%) / val (20%) / test (20%, locked).

Creates bench/splits/<name>/ with symlinks to the dev repos and their labels, so
organizers/score.py can be pointed at a split with --bench bench/splits/val.
"""
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEV = ROOT / "bench" / "dev"
OUT = ROOT / "bench" / "splits"
SEED = 20261128

repos = sorted(p.name.removesuffix(".labels.json") for p in DEV.glob("*.labels.json"))
random.Random(SEED).shuffle(repos)
n = len(repos)
cut1, cut2 = int(n * 0.6), int(n * 0.8)
splits = {"tune": repos[:cut1], "val": repos[cut1:cut2], "test": repos[cut2:]}
for name, items in splits.items():
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    for r in items:
        for src in (DEV / r, DEV / f"{r}.labels.json"):
            link = d / src.name
            if not link.exists():
                link.symlink_to(src)
    (OUT / f"{name}.txt").write_text("\n".join(sorted(items)) + "\n")
    print(name, len(items))
