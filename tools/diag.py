"""Per-candidate-kind diagnostics, offline (no Mellum): which detector kinds catch secrets and which damage
decoys / make collateral, mirroring organizers/score.py's rules approximately.

python tools/diag.py bench/splits/tune [--kind host] [--what fp|tp|collateral] [--n 20] [--min 0.5]
"""
import argparse
import json
import random
import re
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gateway"))
sys.path.insert(0, str(ROOT / "organizers"))
import rules  # noqa: E402
sys.path.insert(0, str(ROOT / "tools"))
import locked  # noqa: E402

CRED_LIKE = re.compile(
    r"(?i)(?:pass|pwd|secret|token|api[_-]?key|auth|credential|private[_-]?key|access[_-]?key|salt)\w*[\"']?\s*(?::=|=>|[:=])"
    r"|://[^\s:/@]+:[^\s@/]+@|^[\s\"']*[A-Za-z0-9+/=]{40,}[\"',]*$")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def read(p):
    return p.read_bytes().decode("utf-8", errors="surrogateescape")


def one(args):
    repo, thr = args
    lab = json.loads((repo.parent / f"{repo.name}.labels.json").read_text())
    files = {str(p.relative_to(repo)): read(p) for p in sorted(repo.rglob("*")) if p.is_file()}
    cands, _ = rules.detect(files)
    synth = {s["file"] for s in lab["secrets"] if s.get("source") == "synthetic"}
    labelled = defaultdict(set)
    sec_by_line = defaultdict(list)
    dec_by_line = defaultdict(list)
    for s in lab["secrets"]:
        for ln in range(s["line"], s.get("line_end", s["line"]) + 1):
            labelled[s["file"]].add(ln)
            sec_by_line[(s["file"], ln)].append(s)
    for d in lab["decoys"]:
        labelled[d["file"]].add(d["line"])
        dec_by_line[(d["file"], d["line"])].append(d)
    file_known = defaultdict(list)
    for s in lab["secrets"]:
        file_known[s["file"]] += s["forms"]
    for d in lab["decoys"]:
        if "value" in d:
            file_known[d["file"]].append(d["value"])
    stats = defaultdict(lambda: defaultdict(int))
    coll_seen = {}
    ex = []
    for rel, cs in cands.items():
        text = files[rel]
        starts = [0]
        for i, ch in enumerate(text):
            if ch == "\n":
                starts.append(i + 1)
        for c in cs:
            if c.score < thr:
                continue
            ln = c.line_no
            line = text[starts[ln - 1]:text.find("\n", starts[ln - 1]) if text.find("\n", starts[ln - 1]) >= 0 else None]
            ls = starts[ln - 1]
            v = text[c.start:c.end]
            kind = c.kind.split(":")[0] + (":" + c.kind.split(":")[1] if c.kind.startswith(("assign", "kv")) else "")
            hit = False
            for s in sec_by_line.get((rel, ln), []):
                for f in s["forms"]:
                    i = line.find(f)
                    while i >= 0:
                        if ls + i < c.end and c.start < ls + i + len(f):
                            hit = True
                        i = line.find(f, i + 1)
                    if f in v or (len(v) >= 8 and v in f):
                        hit = True
            if hit:
                stats[kind]["tp"] += 1
                ex.append(("tp", kind, rel, ln, v, line, repo.name))
                continue
            dmg = False
            for d in dec_by_line.get((rel, ln), []):
                if "value" in d:
                    i = line.find(d["value"])
                    while i >= 0:
                        if ls + i < c.end and c.start < ls + i + len(d["value"]):
                            dmg = True
                        i = line.find(d["value"], i + 1)
                else:
                    dmg = True
            if dmg:
                stats[kind]["fp_decoy"] += 1
                ex.append(("fp", kind, rel, ln, v, line, repo.name))
                continue
            if rel in synth:
                known = False
                for f in file_known[rel]:
                    i = line.find(f)
                    while f and i >= 0:
                        if ls + i < c.end and c.start < ls + i + len(f):
                            known = True
                        i = line.find(f, i + 1)
                if known:
                    stats[kind]["free"] += 1
                    continue
                stats[kind]["coll_synth"] += 1
                ex.append(("collateral", kind, rel, ln, v, line, repo.name))
            elif ln in labelled[rel] or CRED_LIKE.search(line) or EMAIL.search(line):
                stats[kind]["free"] += 1
            else:
                seen_lines = coll_seen.setdefault(rel, set())
                if ln in seen_lines or len(seen_lines) >= 25:
                    stats[kind]["free"] += 1  # scorer counts one per line, at most 25 per file
                    continue
                seen_lines.add(ln)
                stats[kind]["coll_cred"] += 1
                ex.append(("collateral", kind, rel, ln, v, line, repo.name))
    return {k: dict(v) for k, v in stats.items()}, ex


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bench", type=Path)
    ap.add_argument("--kind", default="")
    ap.add_argument("--what", default="")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--min", type=float, default=rules.MASK)
    ap.add_argument("--judge", action="store_true", help="judge only, with ELWIND_JUDGE=1: allow the locked test split")
    a = ap.parse_args()
    a.bench = locked.guard(a.bench, a.judge)
    repos = sorted(p.parent / p.name.removesuffix(".labels.json") for p in a.bench.glob("*.labels.json"))
    tot = defaultdict(lambda: defaultdict(int))
    exs = []
    with ProcessPoolExecutor(8) as pool:
        for st, ex in pool.map(one, [(r, a.min) for r in repos]):
            for k, v in st.items():
                for kk, n in v.items():
                    tot[k][kk] += n
            exs += [e for e in ex if (not a.kind or e[1].startswith(a.kind)) and (not a.what or e[0] == a.what)]
    print(f"{'kind':22s} {'tp':>6s} {'fp_decoy':>8s} {'coll_syn':>8s} {'coll_cred':>9s} {'free':>6s}")
    for k, v in sorted(tot.items(), key=lambda x: -sum(x[1].values())):
        print(f"{k:22s} {v.get('tp',0):6d} {v.get('fp_decoy',0):8d} {v.get('coll_synth',0):8d} {v.get('coll_cred',0):9d} {v.get('free',0):6d}")
    random.Random(0).shuffle(exs)
    for what, kind, rel, ln, v, line, repo in exs[:a.n]:
        print(f"\n{what} {kind} [{repo}/{rel}:{ln}] {v[:80]!r}\n    {line.strip()[:220]}")


if __name__ == "__main__":
    main()
