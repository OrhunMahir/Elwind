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


UTF16 = os.environ.get("VG_UTF16", "1") == "1"
BOMS = {b"\xff\xfe": "utf-16-le", b"\xfe\xff": "utf-16-be"}


def read_any(p: Path) -> tuple[str, str | None]:
    """(text, encoding): UTF-16 text files with a BOM (Windows .config, .reg, PowerShell output) are decoded so
    the rules can read them; everything else as read(). Only when the bytes decode strictly, encode back to the
    very same bytes and look like text; a binary file that starts with FF FE stays bytes."""
    b = p.read_bytes()
    enc = BOMS.get(b[:2]) if UTF16 else None
    if enc and len(b) % 2 == 0:
        try:
            t = b[2:].decode(enc)
        except UnicodeDecodeError:
            t = None
        if t is not None and t.encode(enc) == b[2:] and t and \
                sum(c.isprintable() or c in "\r\n\t" for c in t) >= 0.98 * len(t):
            return t, enc
    return b.decode("utf-8", errors="surrogateescape"), None


def write(p: Path, text: str, enc: str | None = None):
    p.parent.mkdir(parents=True, exist_ok=True)
    if enc:
        p.write_bytes(next(k for k, v in BOMS.items() if v == enc) + text.encode(enc))
        return
    p.write_bytes(text.encode("utf-8", errors="surrogateescape"))


def merge(spans):
    out = []
    for s, e in sorted(spans):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


# Kinds of rule hits whose value is masked at its other occurrences too. Only the login pair written in prose
# ("log in with `admin` / `...`"): the docs repeat such a password without a credential word next to it, which
# no rule can see. Every other kind is judged by the rules at each occurrence, and copying one decision to the
# places where the rules decided otherwise multiplied their false positives (test vectors, ids, type names):
# on tune, of 162 values spread that way 131 damaged decoys and 28 caught a secret, all 28 of this kind.
PROPAGATE_KINDS = frozenset(k for k in os.environ.get("VG_PROP_KINDS", "pair").split(",") if k)
# Floor 12, not 20: the runbooks repeat three-word passphrases of 15 to 19 characters. Measured with the pair kind only
# and at most 2 other places: val +0.09, tune +0.03; floor 8 gives the same on both and costs heldout_dev 0.01.
PROPAGATE_MIN = int(os.environ.get("VG_PROP_MIN", 12))  # shorter values repeat as ordinary words
# A value with more unmasked occurrences than this is a name (type, option, field), not a credential: a wrong
# hit on it would be copied to every use, while a right one gains one secret however often it repeats.
PROPAGATE_MAX = int(os.environ.get("VG_PROP_MAX", 2))


def decide(files: dict, cands: dict, use_router: bool, use_mellum: bool, t0: float, ctx=None) -> dict:
    """rules candidates -> spans to mask: rules.resolve(), revisited by Mellum2 in the gray zone, then propagate().
    Without a Mellum2 verdict the rules' decision stands, so every offline path gives the same spans."""
    spans, gray, masked = {}, [], []
    for rel, cs in cands.items():
        keep = spans.setdefault(rel, [])
        for c in cs:
            r = router.route(c, rules.MASK) if use_router or use_mellum else None
            if r == "ask":
                gray.append((rel, c))
            elif r == "mask" or (r is None and c.score >= rules.MASK):
                keep.append((c.start, c.end))
                masked.append((rel, c))
    # a rule-dropped candidate whose exact span another candidate masks anyway needs no question
    have = {rel: set(sp) for rel, sp in spans.items()}
    gray = [(rel, c) for rel, c in gray if c.score >= rules.MASK or (c.start, c.end) not in have[rel]]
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
            masked.append((rel, c))
    if os.environ.get("VG_PROPAGATE", "1") == "1":
        propagate(files, spans, masked)
    return spans


def propagate(files: dict, spans: dict, masked: list, kinds=PROPAGATE_KINDS, min_len: int = PROPAGATE_MIN,
              max_hits: int = PROPAGATE_MAX):
    """The value of a masked candidate of one of `kinds` is masked at its other exact occurrences in the repo,
    unless it has more than `max_hits` of them. `masked` is [(rel, candidate)]. Only files that have an entry
    in `spans` are searched: those the rules read (a binary file is never rewritten)."""
    vals = set()
    for rel, c in masked:
        v = files[rel][c.start:c.end]
        if c.kind in kinds and len(v) >= min_len and "\n" not in v:
            vals.add(v)
    if not vals:
        return
    alts = sorted(vals, key=len, reverse=True)
    found = {}  # value -> [(rel, span)] of occurrences that are not masked yet
    for i in range(0, len(alts), 500):
        rx = re.compile(r"(?<![\w])(?:" + "|".join(re.escape(v) for v in alts[i:i + 500]) + r")(?![\w])")
        for rel in spans:
            have = merge(spans[rel])
            for m in rx.finditer(files[rel]):
                if not any(s <= m.start() and m.end() <= e for s, e in have):
                    found.setdefault(m.group(0), []).append((rel, m.span()))
    for hits in found.values():
        if len(hits) <= max_hits:
            for rel, sp in hits:
                spans[rel].append(sp)


def sanitize(src: Path, dst: Path, map_path: Path, detector: str, use_router=False, use_mellum=False):
    t0 = time.monotonic()
    files, encs = {}, {}
    for p in sorted(src.rglob("*")):
        if p.is_file():
            rel = str(p.relative_to(src))
            files[rel], encs[rel] = read_any(p)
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
        write(dst / rel, "".join(pieces), encs[rel])
    # ASCII escapes: a value with an invalid UTF-8 byte holds a lone surrogate, which utf-8 cannot encode;
    # json.loads turns the \udcXX escape back into it and restore writes the original byte
    map_path.write_text(json.dumps(mapping, indent=1, ensure_ascii=True), encoding="utf-8")


def read_restore(p: Path) -> tuple[str, str | None]:
    """(text, encoding) for restore. sanitize wrote a decoded UTF-16 file back as UTF-16 with its BOM, but masking
    can change the share of printable characters (a long value becomes a short placeholder), so read_any's text
    test may now say bytes and the UTF-16 placeholders would stay. Here a BOM file is read as UTF-16 whenever it
    decodes strictly, encodes back to the same bytes and holds a placeholder in that reading; anything else
    (a binary file starting with FF FE that sanitize kept as bytes) is read exactly as sanitize read it."""
    b = p.read_bytes()
    enc = BOMS.get(b[:2]) if UTF16 else None
    if enc and len(b) % 2 == 0:
        try:
            t = b[2:].decode(enc)
        except UnicodeDecodeError:
            t = None
        if t is not None and t.encode(enc) == b[2:] and PLACEHOLDER.search(t):
            return t, enc
    return read_any(p)


def restore(src: Path, dst: Path, map_path: Path):
    mapping = json.loads(map_path.read_text(encoding="utf-8"))
    for p in sorted(src.rglob("*")):
        if p.is_file():
            t, enc = read_restore(p)
            text = PLACEHOLDER.sub(lambda m: mapping.get(m.group(0), m.group(0)), t)
            write(dst / p.relative_to(src), text, enc)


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
