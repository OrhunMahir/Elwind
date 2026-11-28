"""List files whose parse breaks after masking, with the masked values on the failing file.
python tools/parsecheck.py bench/dev/<repo> [more repos]"""
import sys, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gateway")); sys.path.insert(0, str(ROOT / "organizers"))
import rules, score  # noqa
for repo in map(Path, sys.argv[1:]):
    files = {str(p.relative_to(repo)): p.read_bytes().decode("utf-8", "surrogateescape") for p in sorted(repo.rglob("*")) if p.is_file()}
    cands, _ = rules.detect(files)
    for rel, cs in cands.items():
        ext = Path(rel).suffix.lower()
        if ext not in score.PARSED_EXT:
            continue
        t = files[rel]
        if not score.parses(Path(rel), t):
            continue
        spans = rules.resolve(cs)
        if not spans:
            continue
        out, last = [], 0
        merged = []
        for s, e in sorted(spans):
            if merged and s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        for s, e in merged:
            out += [t[last:s], "0"]; last = e
        out.append(t[last:])
        if not score.parses(Path(rel), "".join(out)):
            print(f"{repo.name}/{rel}: BROKEN")
            for c in cs:
                if c.score >= rules.MASK:
                    ls = t.rfind("\n", 0, c.start) + 1
                    print(f"    {c.kind} {t[c.start:c.end][:50]!r}  | {t[ls:t.find(chr(10), c.end)][:140]}")
