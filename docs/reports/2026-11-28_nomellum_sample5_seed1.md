# Rules-only run: dev sample 5, seed 1 (rules v22)

Date: 2026-11-28. Baseline for the [Mellum2 run](2026-11-28_mellum_sample5_seed1.md) on the same sample.
No Mellum2 calls, 0 tokens.

## Setup

- Commit: `fb3987a` (main after PR #12, rules v22)
- Gateway: `python3 gateway/gateway.py` (rules only, `MELLUM_KEY` unset)
- Command:
  ```
  env -u MELLUM_KEY python3 organizers/score.py --bench bench/dev --sample 5 --seed 1 --jobs 1 \
    --gateway "python3 gateway/gateway.py" --report results/nomellum.json
  ```

## Result

| Metric | Value |
|---|---|
| Score (F1) | **94.9** |
| Score (F2) | 96.35 |
| Weighted recall | 0.9733 |
| Decoy precision | 0.9259 |
| Integrity | 1.0 |
| Repos / failed | 5 / 0 |
| Run time | 1.1 s |

## Breakdown

**Recall by category**

| Group | Result |
|---|---|
| Internal Host | 29/30 = 96.67% |
| Password | 23/26 = 88.46% |
| Token | 15/15 = 100.00% |
| PII | 14/14 = 100.00% |
| API | 12/12 = 100.00% |
| Internal IP | 11/11 = 100.00% |
| Basic Authorization | 3/3 = 100.00% |
| PEM Private Key | 2/2 = 100.00% |
| Secret | 2/2 = 100.00% |
| JSON Web Token | 2/2 = 100.00% |
| Auth | 1/1 = 100.00% |

**Recall by source**

| Group | Result |
|---|---|
| creddata | 9/11 = 81.82% |
| synthetic | 105/107 = 98.13% |

**Recall by mutation**

| Group | Result |
|---|---|
| none | 9/11 = 81.82% |
| synth:b64 | 17/17 = 100.00% |
| synth:context | 16/17 = 94.12% |
| synth:hex | 2/2 = 100.00% |
| synth:plain | 70/71 = 98.59% |

**Decoy precision by source**

| Group | Result |
|---|---|
| collateral | 0/2 = 0.00% |
| collateral_creddata | 0/7 = 0.00% |
| creddata | 68/69 = 98.55% |
| synthetic | 182/192 = 94.79% |

## Comparison

| Mode | Score | Recall | Decoy precision |
|---|---|---|---|
| Rules only | 94.9 | 0.9733 | 0.9259 |
| Rules + Mellum2 | 96.44 | 0.9822 | 0.9472 |
