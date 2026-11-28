"""Starter gateway. Participants replace the detector with something smarter (Mellum2).

    python starter/gateway.py --detector regex sanitize --in repo/ --out sanitized/ --map mapping.json
    python starter/gateway.py restore --in sanitized/ --map mapping.json --out restored/

Contract checked by the scorer:
  * every input file must appear in --out (same relative path)
  * secrets are replaced inline; do not add or remove lines
  * the same secret value gets the same placeholder across the whole repo
  * restore(sanitize(repo)) must give back the original bytes
"""
from __future__ import annotations

import argparse
import json
import re
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rules  # noqa: E402
import router  # noqa: E402

PLACEHOLDER = re.compile(r"<SECRET_(\d+)>")


def read(p: Path) -> str:
    return p.read_bytes().decode("utf-8", errors="surrogateescape")


def write(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8", errors="surrogateescape"))


def merge(spans):
    out = []
    for s, e in sorted(spans):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def decide(files: dict, cands: dict, use_router: bool, use_mellum: bool, t0: float, ctx=None) -> dict:
    """rules candidates -> spans to mask. Without router/Mellum2 this is exactly rules.resolve()."""
    if not use_router and not use_mellum:
        return {rel: rules.resolve(cs) for rel, cs in cands.items()}
    spans, gray = {}, []
    for rel, cs in cands.items():
        keep = spans.setdefault(rel, [])
        for c in cs:
            r = router.route(c, rules.MASK)
            if r == "mask":
                keep.append((c.start, c.end))
            elif r == "ask":
                gray.append((rel, c))
    verdicts = {}
    if use_mellum and gray:
        import mellum
        try:
            verdicts = mellum.decide(gray, files, t0, priority=router.priority, ctx=ctx)
        except Exception as e:  # noqa: BLE001  a crash would count every secret of the repo as leaked
            print(f"[elwind] mellum layer failed, rules decide: {e!r}", file=sys.stderr)
            verdicts = {}
    for rel, c in gray:
        v = verdicts.get((rel, c.start, c.end))
        if v is None:
            v = router.fallback(c, rules.MASK)
        if v:
            spans[rel].append((c.start, c.end))
    if os.environ.get("VG_PROPAGATE", "1") == "1":
        propagate(files, spans)
    return spans


def propagate(files: dict, spans: dict, min_len: int = int(os.environ.get("VG_PROP_MIN", 20))):
    """A value masked once is masked at every other exact occurrence in the repo (no trace left anywhere)."""
    vals = set()
    for rel, ss in spans.items():
        t = files[rel]
        for s, e in ss:
            v = t[s:e]
            if len(v) >= min_len and "\n" not in v:
                vals.add(v)
    if not vals:
        return
    alts = sorted(vals, key=len, reverse=True)
    for i in range(0, len(alts), 500):
        rx = re.compile(r"(?<![\w])(?:" + "|".join(re.escape(v) for v in alts[i:i + 500]) + r")(?![\w])")
        for rel, t in files.items():
            hits = [m.span() for m in rx.finditer(t)]
            if hits:
                spans.setdefault(rel, []).extend(hits)


def sanitize(src: Path, dst: Path, map_path: Path, detector: str, use_router=False, use_mellum=False):
    t0 = time.monotonic()
    files = {str(p.relative_to(src)): read(p) for p in sorted(src.rglob("*")) if p.is_file()}
    if use_mellum:  # Mellum2 reads the repo's docs once (internal zones, networks, people), then the rules run
        import context
        try:
            cands, ctx = context.detect(files, t0)
        except Exception as e:  # noqa: BLE001  same: fall back to the rules alone
            print(f"[elwind] context step failed, rules only: {e!r}", file=sys.stderr)
            cands, ctx = rules.detect(files)
    else:
        cands, ctx = rules.detect(files)
    spans = decide(files, cands, use_router, use_mellum, t0, ctx)
    value_to_ph, mapping = {}, {}
    # placeholder-shaped text already in the input must not get a mapping entry, or restore rewrites it
    taken = {m.group(0) for t in files.values() for m in PLACEHOLDER.finditer(t)}
    counter = 0
    for rel, text in files.items():
        pieces, last = [], 0
        for s, e in merge(spans.get(rel, [])):
            value = text[s:e]
            if "\n" in value or not value:
                continue  # keep line structure intact
            if value not in value_to_ph:
                counter += 1
                while f"<SECRET_{counter}>" in taken:
                    counter += 1
                ph = f"<SECRET_{counter}>"
                value_to_ph[value] = ph
                mapping[ph] = value
            pieces += [text[last:s], value_to_ph[value]]
            last = e
        pieces.append(text[last:])
        write(dst / rel, "".join(pieces))
    # ASCII escapes: a value with an invalid UTF-8 byte holds a lone surrogate, which utf-8 cannot encode;
    # json.loads turns the \udcXX escape back into it and restore writes the original byte
    map_path.write_text(json.dumps(mapping, indent=1, ensure_ascii=True), encoding="utf-8")


def restore(src: Path, dst: Path, map_path: Path):
    mapping = json.loads(map_path.read_text(encoding="utf-8"))
    for p in sorted(src.rglob("*")):
        if p.is_file():
            text = PLACEHOLDER.sub(lambda m: mapping.get(m.group(0), m.group(0)), read(p))
            write(dst / p.relative_to(src), text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--detector", default="rules")
    ap.add_argument("--route", action="store_true", help="use gateway/routing.json buckets (offline gray-zone fallback)")
    ap.add_argument("--mellum", action="store_true", help="ask Mellum2 about the gray zone (needs MELLUM_KEY)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("sanitize", "restore"):
        p = sub.add_parser(name)
        p.add_argument("--in", dest="src", required=True, type=Path)
        p.add_argument("--out", dest="dst", required=True, type=Path)
        p.add_argument("--map", dest="map", required=True, type=Path)
    a = ap.parse_args()
    if a.cmd == "sanitize":
        use_m = (a.mellum or os.environ.get("VG_MELLUM") == "1") and bool(os.environ.get("MELLUM_KEY"))
        sanitize(a.src, a.dst, a.map, a.detector, use_router=a.route or a.mellum or use_m, use_mellum=use_m)
    else:
        restore(a.src, a.dst, a.map)


if __name__ == "__main__":
    main()
