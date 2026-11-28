# Mellum2 run: dev sample 5, seed 1 (rules v22)

Date: 2026-11-28 12:06 (Europe/Berlin). Run by: orhun.

## Setup

- Commit: `fb3987a` (main after PR #12, rules v22)
- Gateway: `python3 gateway/gateway.py --mellum` (same mode as the Docker image)
- Bench: `bench/dev`, `--sample 5 --seed 1`, `--jobs 1`
- Command: `tools/mellum_score.sh orhun "mellum v2 revisit, rules v22" 5 1`
- Cache: empty (fresh worktree), so every request went to Mellum2

## Result

| Metric | Value |
|---|---|
| Score | **96.44** |
| Weighted recall | 0.9822 |
| Decoy precision | 0.9472 |
| Repos | 5 |

## Token usage

| Requests | Cache hits | Prompt tokens | Completion tokens | Total | Cumulative (team) |
|---|---|---|---|---|---|
| 7 | 0 | 6,165 | 26,653 | 32,818 | 147,049 of 2,000,000 |

Ledger line in `mellum_usage.tsv`:

```
11-28 12:06	orhun	mellum v2 revisit, rules v22	5	1	5	7	6165	26653	32818	147049	96.44
```

## Comparison

The same sample without Mellum2 scores 94.90 ([report](2026-11-28_nomellum_sample5_seed1.md)). Mellum2 adds
**+1.54** points, with recall +0.0089 and decoy precision +0.0213. Decision: keep the image in `--mellum` mode.

## Notes

- The per-category breakdown of this run was not kept: the JSON report lived in a temporary worktree that was
  removed after the run. Getting it again would cost another Mellum2 run, so it was not repeated.
