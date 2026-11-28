# Who does what (Elwind)

Two people, one repo, working in parallel. Keep this file short and current. Pull before you push, never force-push.

## Ownership

| Area | Owner | Files |
|---|---|---|
| Rule detector, offline score, dev split, score history | Orhun | `gateway/rules.py`, `tools/split.py`, `tools/analyze.py`, `tools/diag.py`, `docs/SCORE_HISTORY.md` |
| Mellum2 layer: gray-zone routing, batching, time/token budget, fail-closed (Mellum2 only revisits unreliable rule decisions; offline = plain rules) | Batu | `gateway/mellum.py`, `gateway/router.py`, `gateway/routing.json`, `tools/calib.py` |
| Docker image check, agent demo (shadow-folder wrapper), ACP agent for JetBrains Air (bonus) | Batu | `demo/`, `acp/` |
| Shared: announce first, then a small PR | both | `gateway/gateway.py`, `gateway/Dockerfile`, `MELLUM_BUDGET.md`, `mellum_usage.tsv` |

Product features outside the gateway (Batu, `acp/` and `demo/` only; nothing in the scored image, which
copies only `gateway/*.py` and `routing.json`): demo page `demo/elwind_view.py`, Elwind Vault view, prompt guard,
`.elwind.toml` policy (`acp/elwind_policy.py`), never-send files, audit log, egress check. They do not touch
`rules.py`, scoring, Docker or Mellum runs. The ACP agent and the demos call Mellum2 only (no model override).

Batu writes the demo, the ACP agent and the Docker-related code; the heavy Docker builds and runs happen on
Orhun's machine or in CI.

## Which machine runs what

| Machine | Runs |
|---|---|
| Orhun's (stronger) | All heavy runs: full dev scoring (`--jobs 8`), Docker builds and runs, locked-test judge runs, Mellum2 sample runs. Merges. |
| Batu's (8 GB RAM) | Light runs only: `--jobs 2` to `4`, `--sample`. Mellum layer and ACP/Air demo work. |

- Need a heavy measurement on Batu's side? Ask Orhun (name the branch and the command), or open a PR and let CI
  measure it.
- Mellum2 runs are started by a human on Orhun's machine, where the key is used. One run at a time, `--sample`
  only (`MELLUM_BUDGET.md`), and every run is logged in `mellum_usage.tsv` and committed. Batu asks Orhun for them.

## Agents on Orhun's side

| Agent | Scope |
|---|---|
| builder-1 | `gateway/rules.py` only |
| builder-2 | Supports Batu's Mellum files through PRs that Batu reviews: recalibrate `routing.json` on the current rules; a Mellum2 call with docs context for internal hosts and names |
| qa-integrity | Re-checks integrity and timing after each merge |
| judge | Locked test split: 2 runs left (the Mellum version and the final one) |

## Locked test split (judge only)

The test split (48 of the 236 dev repos) is the only untouched estimate of the hidden-set score. It lives
outside the repo, in `HackaTUM/locked-test/` next to the main checkout (`test/` symlinks + `test.txt`), never in
`bench/splits/`. `tools/split.py` writes only `tune` and `val`. Every tool that takes a split or a bench folder
(`run.sh`, `calib.py`, `mellum_sim.py`, `diag.py`, `analyze.py`, `paraphrase_docs.py`, `integrity_check.py`)
refuses `test`, the locked folder and any folder holding a test repo, unless both `--judge` and `ELWIND_JUDGE=1`
are set. The agents' Bash guard blocks commands that mention either, so only a judge session that Orhun starts
with `ELWIND_JUDGE=1` in its environment can run it, after his yes for that run:

    ELWIND_JUDGE=1 python3 tools/split.py --judge          # (re)write HackaTUM/locked-test/
    ELWIND_JUDGE=1 tools/run.sh --judge test judge-<label>

A seatbelt, not a sandbox: `bench/dev` still holds the test repos and `organizers/score.py` is unchanged.
Tune on `tune`; validate on `val`, holdout_synth, heldout_dev and reworded docs.

## Process (everyone)

1. Own branch and a pull request. No direct pushes to `main`.
2. CI is green before a merge. GitHub does not enforce this on our plan, so check it on the PR page.
3. Commits are authored by the human owner (your own git name and e-mail), with no AI trailers. Once per clone:
   `git config core.hooksPath .githooks`
4. Changes to shared files are announced first and kept small.
5. After any `rules.py` change that moves scores, run `python3 tools/calib.py --split tune --write` (offline)
   and commit the new `routing.json`.
6. Batu does not edit `rules.py`. Miss classes go to the notes below.
7. Final routing: the last `routing.json` is calibrated on the last `rules.py`. Orhun posts "rules frozen"
   on the PR of his last rules change (target: Sun 29.11 07:00 Berlin). Batu then opens one recalibration PR
   on that main. A recalibration PR whose rules version is no longer main's is closed, not merged.

An alternative rule detector written in parallel before we synced is parked on branch `batu/alt-detector`
(`alt/`). It is not the submission; only harvest ideas from it.

## How the Mellum2 layer plugs in

`rules.detect()` -> every candidate has `(kind, score)` -> `router.route()` looks the bucket up in
`gateway/routing.json` (share of real secrets per bucket on the tune split, made by
`python3 tools/calib.py --split tune --write`). Only unreliable rule decisions are asked, in batches, most
uncertain first; no verdict in time = the rules decision stays.

## Notes for rules.py (from calibration on tune, rules v1)
- `prose|0.55`: 157 TP vs 7378 FP. Masked today, almost always wrong.
- `assign:neutral|0.85`, `assign:strong|0.9` and `prose|0.71` are coin flips (p 0.29-0.48): Mellum2 territory.
- `iban|0.85` (0/94) and `ip|0.8` (0/71) are always decoys in tune.
- `authhdr|0.6` 8 TP / 573 FP.
