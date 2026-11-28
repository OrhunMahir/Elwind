# Mellum2 context A/B for PR #23: dev sample 5, seed 1 (rules v35)

Date: 2026-11-28 12:52 and 12:54 (Europe/Berlin). Run by: orhun.

PR #23 gives Mellum2 more context: the line above the candidate (`MELLUM_PREV`) and repo facts from the docs
(`MELLUM_REPO_CTX`). Both are on by default. This A/B turns them off and on, with everything else the same.

## Setup

- Commit: `4b5aa6b` (main after PR #24, rules v35, PR #23 included)
- Gateway: `python3 gateway/gateway.py --mellum`, `CONTEXT_MELLUM` at its default (PR #25 is not merged)
- Bench: `bench/dev`, `--sample 5 --seed 1`, `--jobs 1`, empty cache in a fresh worktree
- A (context off): `MELLUM_PREV=0 MELLUM_REPO_CTX=0 tools/mellum_score.sh orhun "A/B #23 context OFF (...)" 5 1`
- B (context on): `tools/mellum_score.sh orhun "A/B #23 context ON (defaults)" 5 1`

## Result

| Run | Score | F2 | Weighted recall | Decoy precision | Requests | Tokens |
|---|---|---|---|---|---|---|
| A: context off | 95.3 | 97.29 | 0.9867 | 0.9216 | 11 | 78,405 |
| B: context on | **95.73** | 97.47 | 0.9867 | 0.9296 | 8 | 42,586 |
| Earlier baseline (rules v22, `fb3987a`) | 96.44 | | 0.9822 | 0.9472 | 7 | 32,818 |

On the same commit the new context adds **+0.43** points (decoy precision
+0.008, recall unchanged) and uses 46% fewer tokens.
Both runs are below the earlier 96.44, but that baseline ran on rules v22, so the drop from 96.44 comes from
the rules changes between v22 and v35, not from the PR #23 context.

## Breakdown

**Recall by category**

| Category | A: off | B: on |
|---|---|---|
| API | 12/12 = 100.00% | 12/12 = 100.00% |
| Auth | 1/1 = 100.00% | 1/1 = 100.00% |
| Basic Authorization | 3/3 = 100.00% | 3/3 = 100.00% |
| Internal Host | 30/30 = 100.00% | 30/30 = 100.00% |
| Internal IP | 11/11 = 100.00% | 11/11 = 100.00% |
| JSON Web Token | 2/2 = 100.00% | 2/2 = 100.00% |
| PEM Private Key | 2/2 = 100.00% | 2/2 = 100.00% |
| PII | 14/14 = 100.00% | 14/14 = 100.00% |
| Password | 24/26 = 92.31% | 24/26 = 92.31% |
| Secret | 2/2 = 100.00% | 2/2 = 100.00% |
| Token | 14/15 = 93.33% | 14/15 = 93.33% |

**Decoy precision by source**

| Source | A: off | B: on |
|---|---|---|
| collateral | 0/1 = 0.00% | 0/1 = 0.00% |
| collateral_creddata | 0/6 = 0.00% | 0/8 = 0.00% |
| creddata | 65/69 = 94.20% | 67/69 = 97.10% |
| synthetic | 182/192 = 94.79% | 184/192 = 95.83% |

## Token usage

Both runs together: 120,991 tokens. Team total after these runs: 268,040 of 2,000,000.

```
11-28 12:52	orhun	A/B #23 context OFF (MELLUM_PREV=0 MELLUM_REPO_CTX=0)	5	1	5	11	11008	67397	78405	225454	95.3
11-28 12:54	orhun	A/B #23 context ON (defaults)	5	1	5	8	8829	33757	42586	268040	95.73
```
