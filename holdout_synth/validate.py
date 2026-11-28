#!/usr/bin/env python3
"""Sanity-check holdout labels: every form is in its file, decoys sit on their line, originals parse."""
import collections
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "organizers"))
import score  # noqa: E402

args = [x for x in sys.argv[1:] if not x.startswith("--")]
CHECK_PARSE = "--no-parse" not in sys.argv  # CredData originals often do not parse; the scorer skips those
bench = Path(args[0]) if args else ROOT / "out"
bad, parse_bad, n = 0, collections.Counter(), 0
for lp in sorted(glob.glob(str(bench / "*.labels.json"))):
    d = json.load(open(lp, encoding="utf-8"))
    repo = bench / d["repo"]
    for s in d["secrets"]:
        t = (repo / s["file"]).read_bytes().decode("utf-8", "surrogateescape")
        if s["multiline"]:
            ok = all(x in t for x in s["forms"])
        else:
            ok = s["forms"][0] in t.split("\n")[s["line"] - 1]
        if not ok:
            bad += 1
            print("secret not found:", lp, s["id"], s.get("kind", s["category"]))
    for x in d["decoys"]:
        line = (repo / x["file"]).read_bytes().decode("utf-8", "surrogateescape").split("\n")[x["line"] - 1]
        if ("value" in x and x["value"] not in line) or ("whole_line" in x and x["whole_line"] != line):
            bad += 1
            print("decoy not found:", lp, x)
    for p in repo.rglob("*") if CHECK_PARSE else ():
        if p.is_file():
            n += 1
            if score.parses(p, p.read_text(encoding="utf-8")) is False:
                parse_bad[p.suffix] += 1
                print("does not parse:", p)
print(f"{n} files, {bad} bad labels, parse failures: {dict(parse_bad)}")
sys.exit(1 if bad or parse_bad else 0)
