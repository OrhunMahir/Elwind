# Who does what (Elwind / VeilGate)

Two people, two coding agents, one repo. Keep this file short and current. Pull before you push, never force-push.

| Area | Owner | Files |
|---|---|---|
| Rule detector, offline score, dev split, score history | Orhun (+ his Claude) | `gateway/rules.py`, `tools/split.py`, `tools/analyze.py`, `tools/diag.py`, `docs/SCORE_HISTORY.md` |
| Mellum2 layer: gray-zone routing, batching, time/token budget, fail-closed | Batu (+ his Claude) | `gateway/mellum.py`, `gateway/router.py`, `gateway/routing.json`, `tools/calib.py` |
| Docker image check, agent demo (shadow-folder wrapper), ACP agent for JetBrains Air (bonus) | Batu (+ his Claude) | `demo/`, `acp/` |
| Shared, change in small steps | both | `gateway/gateway.py`, `gateway/Dockerfile`, `MELLUM_BUDGET.md`, `mellum_usage.tsv` |

Rules between the two agents
- Batu's Claude does not edit `rules.py`. Miss classes it finds go to the "Notes for rules.py" list below.
- Mellum2 runs follow `MELLUM_BUDGET.md` (one run at a time, `--sample` only, logged in `mellum_usage.tsv`).
  Batu's Claude runs them on Batu's Mac (the cloud sandbox cannot reach the Mellum2 API).
- An alternative rule detector written in parallel before we synced is parked on branch `batu/alt-detector`
  (`alt/`). It is not the submission; only harvest ideas from it.

## How the Mellum2 layer plugs in

`rules.detect()` -> every candidate has `(kind, score)` -> `router.route()` looks the bucket up in
`gateway/routing.json` (share of real secrets per bucket on the tune split, made by
`python3 tools/calib.py --split tune --write`): mask / drop / ask. "ask" candidates go to Mellum2 in batches,
most uncertain first; no verdict = masked (fail closed); not asked in time = bucket fallback.
**When `rules.py` changes its scores, re-run `tools/calib.py --split tune --write`** (40 s, offline) so the table matches.

## Notes for rules.py (from calibration on tune, rules v1)
- `prose|0.55`: 157 TP vs 7378 FP. Masked today, almost always wrong.
- `assign:neutral|0.85`, `assign:strong|0.9` and `prose|0.71` are coin flips (p 0.29-0.48): Mellum2 territory.
- `iban|0.85` (0/94) and `ip|0.8` (0/71) are always decoys in tune.
- `authhdr|0.6` 8 TP / 573 FP.
