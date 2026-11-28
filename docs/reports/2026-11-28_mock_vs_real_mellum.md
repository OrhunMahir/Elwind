# Fake Mellum2 vs real Mellum2: dev sample 5, seed 1 (rules v35)

Date: 2026-11-28 (Europe/Berlin). Offline only, no key used.

Question: how well does `tools/mock_mellum.py` (a fake endpoint that answers from the labels, flipping a
share of verdicts at random) predict the real Mellum2 runs of PR #27?

## Setup

- Same commit as the real A/B: `4b5aa6b` (rules v35), `bench/dev --sample 5 --seed 1 --jobs 1`,
  `gateway.py --mellum`, context off = `MELLUM_PREV=0 MELLUM_REPO_CTX=0`, on = defaults.
- Mock: `--accuracy` 1.0 (one run), and 0.9 / 0.85 / 0.8 / 0.7 (three mock seeds each, mean shown).
- Same sample offline: rules only **94.53**, `--route` (Mellum2 unreachable) **94.94**.

## Score

| | context off | context on | on − off |
|---|---|---|---|
| **real Mellum2** (PR #27) | **95.30** | **95.73** | **+0.43** |
| mock acc 1.0 | 97.25 | 97.25 | 0.00 |
| mock acc 0.9 | 95.72 (96.62 / 95.38 / 95.17) | 95.80 (96.85 / 95.38 / 95.17) | +0.08 |
| mock acc 0.85 | 95.12 (96.43 / 94.76 / 94.18) | 95.20 (96.43 / 94.76 / 94.42) | +0.08 |
| mock acc 0.8 | 94.50 | 94.42 | −0.08 |
| mock acc 0.7 | 93.24 | 93.24 | 0.00 |

- **Accuracy:** real Mellum2 behaves like a mock at about **0.87 (context off)** and **0.9 (context on)**.
  The two real runs fall between the 0.85 and 0.9 rows, and each mock row spreads ±1 point across seeds
  on 5 repos. The real runs are single runs, so the true spread is likely similar.
- **Kind of errors:** the real errors are mostly on decoys. Real recall is 0.987 with precision 0.92–0.93.
  The mock at 0.85–0.9 has recall 0.98–0.99 and precision ~0.95, because its errors fall evenly on secrets
  and decoys. Real Mellum2 says SECRET too often. That fits the prompt ("when in doubt … SECRET") and
  `got.get(n, True)`.
- **Direction:** the mock **cannot** predict the on/off effect. Its accuracy is fixed and does not depend
  on the prompt, so a better prompt cannot show up as a better mock answer. The mock measures plumbing,
  budget and robustness (what a given accuracy is worth, failure paths), not prompt quality.
- **Break-even:** on this sample Mellum2 beats `--route` (94.94) from a mock accuracy of about 0.82 upward.
  Below that, asking costs points.

## Tokens and requests

| | requests | prompt tokens | completion tokens | completion per asked value |
|---|---|---|---|---|
| real, off | 11 | 11,008 | 67,397 | ~1,430 |
| real, on | 8 | 8,829 | 33,757 | ~720 |
| mock (both) | 6 | 4,418 / 5,420 | 12,280 | 260 (fixed in the mock) |

About 47 values were asked: (12,280 − 6 × 10) / 260 in the mock, with the same router and the same values
in the real run.

- The mock uses JetBrains' figure of ~250 thinking tokens per candidate. Real Mellum2 thinks **3–6× more**
  per value: ~720 with context, ~1,430 without. More context means less thinking, which is why "on" was
  cheaper.
- The real runs made **2–5 more requests** than the 6 batches. The likely cause is empty answers (thinking
  used up `max_tokens` 8000), which are retried. Each retry costs a full batch of thinking. This also
  explains most of the token gap between off and on.
- Prompt tokens: the mock's `len/3` estimate is about 2× too low, but prompt tokens are only ~15% of the
  total.

## Consequences

1. Token estimates for real runs: about **800–1,500 completion tokens per asked value**, not 250.
   For `--sample 5`, that is 40k–80k tokens.
2. Thinking length drives both budget and latency (300 s limit). Smaller batches avoid empty answers and
   the retries they cause. A separate PR will look at capping thinking (max_tokens per batch, a shorter
   answer format), using the mock only.
3. The mock should use ~1,000 completion tokens per value by default and simulate "thinking ran out"
   empty answers when a batch is large. That change goes with the mock work in PR #25.
4. Use the mock to compare budgets, batching, routing and failure handling. Do not use it to compare
   prompts.
