"""Routing: which rule candidates are masked, dropped, or sent to Mellum2.

routing.json holds, per (kind, score) bucket of rules.py, the share of candidates that were real secrets on
the tune split (`tools/calib.py --split tune --write`). Only statistics, no values. Buckets:

  rules mask, p >= ASK_HI         mask (rules are reliable here)
  rules mask, p <  ASK_HI         gray zone: ask Mellum2
  rules drop, p >= ASK_DROP_MIN   gray zone: ask Mellum2 (off by default: ASK_DROP_MIN 1.01)
  rules drop, bucket in ASK_DROP  ask Mellum2 after the gray zone, a few values per repo (see ASK_DROP)
  rules drop, otherwise           drop
  unknown bucket                  rules decide (re-run tools/calib.py after rules.py changes)
Without a Mellum2 verdict the rules' decision stands, so offline output equals plain rules.

Within the gray zone the most uncertain buckets (p near 0.5) and the ones with the most
weight are asked first, so a tight Mellum2 budget is spent where it moves the score most.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

# Real Mellum2 errs mostly one way: it calls decoys SECRET (PR #27: recall 0.987, decoy precision 0.92).
# So rule-dropped candidates are not asked (a SECRET there is more often a decoy than a catch), and
# rule-masked ones up to p 0.92 are, where a SAFE can win back a decoy. Tuned on tune with the one-sided
# mock (--fp-rate 0.35 --fn-rate 0.02); VG_ASK_DROP_MIN=0.30 brings back the asking of dropped buckets.
ASK_HI = float(os.environ.get("VG_ASK_HI", 0.92))
ASK_DROP_MIN = float(os.environ.get("VG_ASK_DROP_MIN", 1.01))
# The exception, measured with real Mellum2 on 2026-11-29 (docs/SCORE_HISTORY.md, "dropped-bucket run"): a value
# assigned to a key name the rules do not know, just under the mask threshold. A renamed key hides a real
# credential there and no format rule can tell it from the ordinary strings around it. On these buckets
# Mellum2 did not err the usual way: it called very few harmless values SECRET. They are asked after the
# gray zone, at most MELLUM_MAX_DROP values per repo, and without an answer they stay dropped (mellum.py).
# VG_ASK_DROP= (empty) switches it off.
ASK_DROP = frozenset(b for b in os.environ.get(
    "VG_ASK_DROP", "assign:neutral|0.28,assign:neutral|0.3,assign:neutral|0.45").split(",") if b)

_TABLE = None


def table():
    global _TABLE
    if _TABLE is None:
        p = Path(__file__).with_name("routing.json")
        _TABLE = json.loads(p.read_text()) if p.exists() and not os.environ.get("VG_NO_ROUTING") else {}
    return _TABLE


def bucket(c) -> str:
    return f"{c.kind}|{round(c.score, 2)}"


def bucket_p(c):
    t = table().get(bucket(c))
    return None if t is None else t["p"]


def ask_dropped(c, mask_threshold=0.5) -> bool:
    """a rule-dropped candidate that Mellum2 is asked about all the same"""
    return c.score < mask_threshold and bucket(c) in ASK_DROP


def route(c, mask_threshold=0.5) -> str:
    """Mellum2 only revisits rule decisions whose bucket is unreliable; offline the rules decide."""
    p = bucket_p(c)
    masked = c.score >= mask_threshold
    if ask_dropped(c, mask_threshold):
        return "ask"
    if p is None:
        return "mask" if masked else "drop"
    if masked:
        return "mask" if p >= ASK_HI else "ask"
    return "ask" if p >= ASK_DROP_MIN else "drop"


def fallback(c, mask_threshold=0.5) -> bool:
    """no Mellum2 verdict (not asked in time): keep the rules' decision"""
    return c.score >= mask_threshold


def priority(c) -> float:
    """lower = ask first: buckets closest to a coin flip. The rule-dropped ones of ASK_DROP come after all of
    them, in an order fixed by their position (a hash: the few that are asked are not just the top of a file)"""
    if ask_dropped(c):
        return 1.0 + int(hashlib.sha256(f"{c.start}:{c.end}:{c.line_no}".encode()).hexdigest()[:8], 16) / 2 ** 32
    p = bucket_p(c)
    return abs((0.5 if p is None else p) - 0.5)
