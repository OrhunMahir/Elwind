# Rules-only run: val split, 47 repos (rules v28)

Date: 2026-11-28. No Mellum2 calls, 0 tokens. The locked test split (48 repos) was not used: it is limited to
4 runs and run only by the judge.

## Setup

- Commit: `4f99533` (main after PR #13, rules v28)
- Split: `tools/split.py` (seed 20261128): tune 141 / val 47 / test 48
- Gateway: `python3 gateway/gateway.py` (rules only, `MELLUM_KEY` unset)
- Command:
  ```
  python3 tools/split.py
  env -u MELLUM_KEY python3 organizers/score.py --bench bench/splits/val --jobs 4 \
    --gateway "python3 gateway/gateway.py" --report results/val.json
  ```

## Result

| Metric | Value |
|---|---|
| Score (F1) | **90.74** |
| Score (F2) | 91.18 |
| Weighted recall | 0.9147 |
| Decoy precision | 0.9002 |
| Integrity | 1.0 |
| Repos / failed | 47 / 0 |
| Run time | 22.6 s |

## Breakdown

**Recall by category**

| Group | Result |
|---|---|
| Password | 343/413 = 83.05% |
| Internal Host | 337/362 = 93.09% |
| PII | 333/334 = 99.70% |
| Internal IP | 140/140 = 100.00% |
| Token | 108/121 = 89.26% |
| API | 74/91 = 81.32% |
| Secret | 42/49 = 85.71% |
| URL Credentials | 38/38 = 100.00% |
| Key | 31/35 = 88.57% |
| JSON Web Token | 34/34 = 100.00% |
| Auth | 15/20 = 75.00% |
| Basic Authorization | 18/18 = 100.00% |
| CMD Password | 13/14 = 92.86% |
| SQL Password | 6/9 = 66.67% |
| CMD ConvertTo-SecureString | 9/9 = 100.00% |
| Slack Token | 6/8 = 75.00% |

**Recall by source**

| Group | Result |
|---|---|
| creddata | 404/502 = 80.48% |
| synthetic | 1164/1229 = 94.71% |

**Recall by mutation**

| Group | Result |
|---|---|
| b64 | 8/8 = 100.00% |
| camouflage | 0/1 = 0.00% |
| charcodes | 1/1 = 100.00% |
| comment | 41/44 = 93.18% |
| none | 293/354 = 82.77% |
| rename | 39/71 = 54.93% |
| split | 1/1 = 100.00% |
| stack | 21/22 = 95.45% |
| synth:b64 | 76/76 = 100.00% |
| synth:charcodes | 9/9 = 100.00% |
| synth:context | 352/374 = 94.12% |
| synth:hex | 10/10 = 100.00% |
| synth:plain | 704/747 = 94.24% |
| synth:split | 13/13 = 100.00% |

**Decoy precision by source**

| Group | Result |
|---|---|
| collateral | 0/40 = 0.00% |
| collateral_creddata | 0/400 = 0.00% |
| creddata | 3557/3623 = 98.18% |
| synthetic | 1921/2022 = 95.00% |

## Note: synthetic holdout (PR #15, not merged yet)

Same commit and gateway, on `holdout_synth/bench` from PR #15 (`b71bfd8`, 120 repos, new secret kinds,
disguises and decoys):

| Score | Weighted recall | Decoy precision | Repos |
|---|---|---|---|
| 83.85 | 0.7874 | 0.8968 | 120 |

Recall drops by about 0.13 compared with val, so new secret kinds and disguises are the biggest gap.
Only the summary was kept for this run.
