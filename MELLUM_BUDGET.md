# Mellum2 budget rules (read before any Mellum2 call)

The team has **one** Mellum2 key, shared by Orhun, Batu and every agent working for them.
Every token one of us spends is gone for everyone. These rules apply to humans and AI agents alike.

## The limits

| Limit | Value (JetBrains slides, may change on Discord) |
|---|---|
| Requests per minute | 10 per key |
| Tokens per minute | 50,000 per key (thinking included) |
| Total budget | about 2,000,000 tokens per key, then the key returns errors |
| Parallel requests | 2 at the start of the hackathon |
| Cost per candidate | about 250 thinking tokens, thinking cannot be switched off |

Final scoring runs our image with the **organizers' scoring key** (rpm limit per key, 300 s per repo for
sanitize and again for restore, container start included). So the design target is the same: few, well
batched requests per repo, and a correct answer when Mellum2 gives none.

## Rules

1. **Offline first.** Every detector change is measured offline (rules only, no key). Mellum2 is only
   measured after the offline score on `val` went up.
2. **Never run Mellum2 on all of dev.** Only `--sample N --seed S` runs, N ≤ 5 by default, N ≤ 20 only
   when Orhun says so. Same sample + seed every time so runs stay comparable.
3. **One Mellum2 run at a time for the whole team.** Before starting one, say so in the team chat.
   `--jobs 1` with `MELLUM_THREADS` ≤ 2 (requests in flight = jobs × threads).
4. **Gray zone only.** Candidates that rules decide with confidence (known token formats, PEM blocks,
   hashes, placeholders, public hosts) never go to Mellum2. Only the uncertain band is asked.
5. **Batch and cache.** Many candidates per request (one request per file group), each distinct value
   asked once per repo, repo-level context (internal zones from docs) asked once per repo.
6. **Fail closed.** No verdict (429, timeout, empty answer, budget over) means the candidate keeps its
   rule decision or is masked. Never treat "no answer" as safe.
7. **Global time budget per repo.** Stop asking Mellum2 well before 300 s (default budget 200 s).
8. **Log every run.** Every Mellum2 run appends one line to [`mellum_usage.tsv`](mellum_usage.tsv):
   who, what, sample, requests, prompt / completion / total tokens, cumulative total. Commit it with
   the result. `tools/mellum_score.sh` does this automatically.
9. **Never put the key anywhere** except `.env` (git-ignored): not in code, Dockerfile, logs, commits,
   chat or screenshots. The gateway reads `MELLUM_KEY` (and `MELLUM_URL` if set) from the environment.
10. **No other models, no secret scanners** at runtime (see README). Agents write the code; the gateway
    only ever calls Mellum2.

## How to run a Mellum2 measurement

```bash
set -a; . ./.env; set +a
tools/mellum_score.sh <who> "<what changed>" 5 1     # sample 5 repos, seed 1, logs usage
```

Only humans run this; agents hand over the command.

- Identical requests are answered from `results/mellum_cache/` (git-ignored, never in the Docker image) and
  cost nothing. Use `MELLUM_NO_CACHE=1` to measure timing or the model's variance with fresh calls.
- The script prints what is left of the 2,000,000 tokens before and after the run. To only look:
  `tools/mellum_score.sh --budget`. It counts logged runs only.
- Tokens are counted by the cache proxy (`tools/mellum_cache.py`), which sits between the gateway and Mellum2,
  so the gateway needs no usage logging of its own. Failed or interrupted runs are logged too.

## Rough cost table

| Run | Tokens (estimate) |
|---|---|
| 1 repo, gray zone only, ~40 candidates | ~10k–15k |
| `--sample 5` | ~50k–80k |
| `--sample 20` | ~250k |
| starter `mellum` detector on all dev | many millions: **forbidden** |

Current cumulative usage: see the last line of `mellum_usage.tsv`.
