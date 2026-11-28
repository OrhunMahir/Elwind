#!/usr/bin/env python3
"""Per-kind breakdown of a score.py --report on the holdout set.

    python3 holdout_synth/breakdown.py results/holdout.json [holdout_synth/bench]
"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen import API_KINDS  # noqa: E402


def family(k):
    """Kind without the API vendor suffix, so small per-vendor buckets roll up into their template."""
    for v in sorted(API_KINDS, key=len, reverse=True):
        if k.endswith("_" + v):
            return k[: -len(v) - 1] + "_*"
    return k

rep = json.load(open(sys.argv[1]))
bench = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent / "bench"
kind = collections.defaultdict(lambda: [0, 0])
mut = collections.defaultdict(lambda: [0, 0])
dec = collections.defaultdict(lambda: [0, 0])
for r in rep["repos"]:
    lab = json.load(open(bench / f"{r['repo']}.labels.json", encoding="utf-8"))
    for s, res in zip(lab["secrets"], r["secrets"]):
        for d in (kind[f"{s['category']} / {family(s['kind'])}"], mut[s["mutation"]]):
            d[0] += not res["leaked"]
            d[1] += 1
    for x, ok in zip(lab["decoys"], r["decoys_intact"]):
        v = x["value"]
        k = ("uuid" if len(v) == 36 and v.count("-") == 4 else "sha512-integrity" if v.startswith("sha512-")
             else "hex digest" if all(c in "0123456789abcdef" for c in v) and len(v) >= 7
             else "ip" if v.replace(".", "").replace("/", "").isdigit() else "other")
        dec[k][0] += ok
        dec[k][1] += 1
s = rep["summary"]
print(f"score {s['score']}  recall {s['recall_weighted']}  decoy precision {s['decoy_precision']}  integrity {s['integrity']}")
print("decoys by source:", s["decoy_precision_by_source"])
print("\n## recall by mutation")
for k, (c, t) in sorted(mut.items(), key=lambda x: x[1][0] / x[1][1]):
    print(f"  {c:4d}/{t:<4d} {c / t:6.1%}  {k}")
print("\n## weakest kinds (recall < 100%)")
for k, (c, t) in sorted(kind.items(), key=lambda x: (x[1][0] / x[1][1], -x[1][1])):
    if c < t:
        print(f"  {c:4d}/{t:<4d} {c / t:6.1%}  {k}")
print("\n## labelled decoys kept intact")
for k, (c, t) in sorted(dec.items()):
    print(f"  {c:4d}/{t:<4d} {c / t:6.1%}  {k}")
