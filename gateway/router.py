"""Routing: which rule candidates are masked, dropped, or sent to Mellum2.

routing.json holds, per (kind, score) bucket of rules.py, the share of candidates that were real secrets on
the tune split (`tools/calib.py --split tune --write`). Only statistics, no values. Buckets:

  p >= ASK_HI           mask right away (rules are reliable here)
  p <  ASK_LO           drop right away (almost always a decoy)
  in between            gray zone: ask Mellum2; without an answer use p >= FALLBACK
  unknown bucket        (rules changed since the table was made) -> the rules' own threshold

Within the gray zone the most uncertain buckets (p near 0.5) and the ones with the most
weight are asked first, so a tight Mellum2 budget is spent where it moves the score most.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ASK_HI = float(os.environ.get("VG_ASK_HI", 0.85))
ASK_LO = float(os.environ.get("VG_ASK_LO", 0.12))
FALLBACK = float(os.environ.get("VG_FALLBACK", 0.40))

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
    p = bucket_p(c)
    if p is None:
        return "mask" if c.score >= mask_threshold else "drop"
    if p >= ASK_HI:
        return "mask"
    if p < ASK_LO:
        return "drop"
    return "ask"


def fallback(c, mask_threshold=0.5) -> bool:
    p = bucket_p(c)
    if p is None:
        return c.score >= mask_threshold
    return p >= FALLBACK


def priority(c) -> float:
    """lower = ask first"""
    p = bucket_p(c)
    return abs((0.5 if p is None else p) - 0.5)
