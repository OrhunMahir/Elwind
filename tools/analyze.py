"""Miss analysis: join a score.py --report with the labels.

python tools/analyze.py results/x.json bench/dev [--show CATEGORY_OR_MUTATION] [--n 20] [--decoys]
Prints a category x mutation miss table (weighted points lost) and optional examples of misses.
"""
import argparse
import json
from collections import defaultdict
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import locked  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("report", type=Path)
ap.add_argument("bench", type=Path)
ap.add_argument("--show", default="")
ap.add_argument("--n", type=int, default=15)
ap.add_argument("--decoys", action="store_true", help="show damaged labelled decoys")
ap.add_argument("--caught", action="store_true", help="show caught instead of missed")
ap.add_argument("--judge", action="store_true", help="judge only, with ELWIND_JUDGE=1: allow the locked test split")
a = ap.parse_args()
a.bench = locked.guard(a.bench, a.judge)

rep = json.loads(a.report.read_text())
print(json.dumps({k: rep["summary"][k] for k in ("score", "recall_weighted", "decoy_precision", "integrity")}))
tab = defaultdict(lambda: [0, 0, 0.0])  # caught, total, lost weight
cats = defaultdict(lambda: [0, 0, 0.0])
muts = defaultdict(lambda: [0, 0, 0.0])
examples = []
dec_bad = []
for r in rep["repos"]:
    lab = json.loads((a.bench / f"{r['repo']}.labels.json").read_text())
    for s, res in zip(lab["secrets"], r["secrets"]):
        w = 1.0 if s["mutation"] == "none" else 2.0
        cat = s["category"].split(":")[0]
        for key, t in (((cat, s["mutation"]), tab), (cat, cats), (s["mutation"], muts)):
            t[key][1] += 1
            if res["leaked"]:
                t[key][2] += w
            else:
                t[key][0] += 1
        if a.show and (res["leaked"] != a.caught) and a.show in (cat, s["mutation"], s["category"], s.get("source")):
            examples.append((r["repo"], s))
    if a.decoys:
        for d, ok in zip(lab["decoys"], r["decoys_intact"]):
            if not ok:
                dec_bad.append((r["repo"], d))

def show(t, title):
    print(f"\n== {title} (caught/total, weighted points lost)")
    for k, (c, n, lost) in sorted(t.items(), key=lambda x: -x[1][2])[:40]:
        print(f"  {str(k):55s} {c:5d}/{n:<5d} lost {lost:7.0f}")

show(cats, "category")
show(muts, "mutation")
show(tab, "category x mutation")
import random
random.Random(0).shuffle(examples)
for repo, s in examples[: a.n]:
    p = a.bench / repo / s["file"]
    try:
        line = p.read_bytes().decode("utf-8", "replace").split("\n")[s["line"] - 1]
    except Exception:
        line = "?"
    print(f"\n[{repo}/{s['file']}:{s['line']}] {s['category']} / {s['mutation']} forms={s['forms'][:3]}")
    print("   ", line[:300])
random.Random(0).shuffle(dec_bad)
for repo, d in dec_bad[: a.n]:
    p = a.bench / repo / d["file"]
    line = p.read_bytes().decode("utf-8", "replace").split("\n")[d["line"] - 1]
    print(f"\nDECOY [{repo}/{d['file']}:{d['line']}] {d.get('source')} value={d.get('value','<whole line>')!r}")
    print("   ", line[:300])
