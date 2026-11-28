"""Calibration of rules.py candidates against dev labels: precision per (kind, score bucket).

    python3 tools/calib.py [--split tune] [--jobs 4]

TP  = candidate overlaps a labelled secret on its line
FP  = overlaps a labelled decoy, or sits in a synthetic (fully known) file without a secret
UNK = unlabelled CredData line
Used to choose which buckets go to Mellum2 (the uncertain ones).
"""
import argparse, json, sys
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gateway"))
import rules  # noqa: E402
sys.path.insert(0, str(ROOT / "tools"))
import locked  # noqa: E402


def read(p):
    return p.read_bytes().decode("utf-8", errors="surrogateescape")


def one(lab):
    labels = json.loads(lab.read_text())
    repo = lab.parent / lab.name.removesuffix(".labels.json")
    files = {str(p.relative_to(repo)): read(p) for p in sorted(repo.rglob("*")) if p.is_file()}
    cands, _ = rules.detect(files)
    synth = {s["file"] for s in labels["secrets"] if s.get("source") == "synthetic"}
    sec = defaultdict(list); dec = defaultdict(list)
    for s in labels["secrets"]:
        for ln in range(s["line"], s.get("line_end", s["line"]) + 1):
            sec[(s["file"], ln)] += s["forms"]
    for d in labels["decoys"]:
        dec[(d["file"], d["line"])].append(d.get("value"))
    out = []
    for rel, cs in cands.items():
        text = files[rel]
        for c in cs:
            ls = text.rfind("\n", 0, c.start) + 1
            le = text.find("\n", c.end); le = len(text) if le < 0 else le
            line = text[ls:le]; v = text[c.start:c.end]
            a, b = c.start - ls, c.end - ls
            def hit(vals):
                for f in vals:
                    if not f:
                        continue
                    i = line.find(f)
                    while i >= 0:
                        if i < b and a < i + len(f):
                            return True
                        i = line.find(f, i + 1)
                return False
            if hit(sec.get((rel, c.line_no), [])):
                t = "TP"
            elif hit(dec.get((rel, c.line_no), [])) or None in dec.get((rel, c.line_no), []) or rel in synth:
                t = "FP"
            else:
                t = "UNK"
            out.append((c.kind, round(c.score, 2), t, rel in synth, v[:60], line.strip()[:160]))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="tune")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--show", default="")
    ap.add_argument("--judge", action="store_true", help="judge only, with ELWIND_JUDGE=1: allow the locked test split")
    ap.add_argument("--write", action="store_true", help="write gateway/routing.json from these statistics")
    a = ap.parse_args()
    bench = locked.guard(a.split if a.split in ("tune", "val", "dev", "test") else ROOT / "bench" / "splits" / a.split, a.judge)
    labs = sorted(bench.glob("*.labels.json"))
    with Pool(a.jobs) as p:
        rows = [r for rs in p.map(one, labs) for r in rs]
    agg = defaultdict(Counter)
    for k, sc, t, syn, v, line in rows:
        agg[(k, sc)][t] += 1
    print(f"{'kind':12} {'score':>5} {'TP':>6} {'FP':>6} {'UNK':>6}  prec(TP/(TP+FP))")
    for (k, sc), c in sorted(agg.items()):
        n = c["TP"] + c["FP"]
        print(f"{k:12} {sc:5} {c['TP']:6} {c['FP']:6} {c['UNK']:6}  {c['TP'] / n if n else float('nan'):.2f}")
    if a.write:
        table = {}
        for (k, sc), c in sorted(agg.items()):
            n = c["TP"] + c["FP"]
            if n < 15:
                continue
            table[f"{k}|{sc}"] = {"p": round(c["TP"] / n, 3), "n": n}
        (ROOT / "gateway" / "routing.json").write_text(json.dumps(table, indent=0, sort_keys=True))
        print("wrote gateway/routing.json", len(table), "buckets")
    if a.show:
        import random
        k, sc = a.show.split(":")
        sel = [r for r in rows if r[0] == k and abs(r[1] - float(sc)) < 0.001]
        for r in random.Random(0).sample(sel, min(30, len(sel))):
            print(r[2], repr(r[4]), "|", r[5])
