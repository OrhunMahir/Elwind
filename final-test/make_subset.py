"""Build the real-Mellum2 subset of the final test as a bench dir of symlinks (ids.json next to this file).

    python3 make_subset.py <dev bench, e.g. bench/dev> <heldout bench, e.g. ../heldout-bench/bench_heldout> <out dir>
"""
import json
import shutil
import sys
from pathlib import Path

ids = json.loads((Path(__file__).parent / "ids.json").read_text())
dev, held, out = (Path(p).resolve() for p in sys.argv[1:4])
if out.exists():
    shutil.rmtree(out)
out.mkdir(parents=True)
for src, repos in ((dev, ids["val"]), (held, ids["blind"])):
    for r in repos:
        lab = src / f"{r}.labels.json"
        if not lab.exists() or not (src / r).is_dir():
            sys.exit(f"missing {r} in {src}")
        (out / lab.name).symlink_to(lab)
        (out / r).symlink_to(src / r)
print(f"{out}: {len(ids['val'])} val + {len(ids['blind'])} heldout_blind repos")
