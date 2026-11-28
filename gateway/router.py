"""Routing: which rule candidates are masked, dropped, or sent to Mellum2.

routing.json holds, per (kind, score) bucket of rules.py, the share of candidates that were real secrets on
the tune split (`tools/calib.py --split tune --write`). Only statistics, no values. Buckets:

  rules mask, p >= ASK_HI         mask (rules are reliable here)
  rules mask, p <  ASK_HI         gray zone: ask Mellum2
  rules drop, p >= ASK_DROP_MIN   gray zone: ask Mellum2 (rules may be missing real secrets here)
  rules drop, otherwise           drop
  unknown bucket                  rules decide (re-run tools/calib.py after rules.py changes)
Without a Mellum2 verdict the rules' decision stands, so offline output equals plain rules.

Within the gray zone the most uncertain buckets (p near 0.5) and the ones with the most
weight are asked first, so a tight Mellum2 budget is spent where it moves the score most.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ASK_HI = float(os.environ.get("VG_ASK_HI", 0.85))
ASK_DROP_MIN = float(os.environ.get("VG_ASK_DROP_MIN", 0.30))

_TABLE = None


def table():
    global _TABLE
    if _TABLE is None:
        p = Path(__file__).with_name("routing.json")
        _TABLE = json.loads(p.read_text()) if p.exists() and not os.environ.get("VG_NO_ROUTING") else {}
    return _TABLE


def bucket_p(c):
    t = table().get(f"{c.kind}|{round(c.score, 2)}")
    return None if t is None else t["p"]


def route(c, mask_threshold=0.5) -> str:
    """Mellum2 only revisits rule decisions whose bucket is unreliable; offline the rules decide."""
    p = bucket_p(c)
    masked = c.score >= mask_threshold
    if p is None:
        return "mask" if masked else "drop"
    if masked:
        return "mask" if p >= ASK_HI else "ask"
    return "ask" if p >= ASK_DROP_MIN else "drop"


def fallback(c, mask_threshold=0.5) -> bool:
    """no Mellum2 verdict (not asked in time): keep the rules' decision"""
    return c.score >= mask_threshold


def priority(c) -> float:
    """lower = ask first: buckets closest to a coin flip"""
    p = bucket_p(c)
    return abs((0.5 if p is None else p) - 0.5)
