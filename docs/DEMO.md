# Elwind live demo (runbook)

Goal for the jury: a real agent fixes code in a project full of secrets, and nothing sensitive ever leaves
the laptop. Three parts, about 3 minutes. Practise once with `VG_OFFLINE=1` (no Mellum2 tokens).

## Pitch order: the demo page first, then Air

```bash
python3 demo/elwind_view.py --fake   # rehearsal: local stand-in LLM, no key, nothing leaves the laptop
python3 demo/elwind_view.py          # live: uses MELLUM_KEY from the repo .env (Mellum2 judge + LLM call)
```

Opens http://127.0.0.1:8765. Six steps, one click (or →/Space) each, ← goes back:
the task, the secrets turning red with their category, each one becoming a `<SECRET_n>`, the typed password
masked too, the exact request the LLM gets (checked: 0 real values in it), and the fix written back with the
real values. Works on a copy of `demo/sample_app`, so nothing needs resetting. Then show the same flow in
JetBrains Air (section 3 / `acp/README.md`).

### Pitch panel (scores + paste-anything masking)

```bash
python3 demo/pitch_panel.py          # http://127.0.0.1:8790, fully offline, never calls Mellum2
```

Two tabs. *Live masking*: paste any code, the real gateway (`--route`, no key, exactly the image's offline
path) masks it; red = secret, green = placeholder, dashed = gray zone Mellum2 would judge online, with a token
estimate. *Scores*: rules only vs mock Mellum2 vs real Mellum2 on every held-out set, read from
`demo/pitch_scores.json` (update the numbers there). The panel drops `MELLUM_KEY` from its environment at start.

## 0. Setup (before the pitch)

```bash
cd ~/Projects/Elwind && git pull --rebase origin main
set -a; . ./.env; set +a                    # MELLUM_KEY, only on the machine that runs the demo
export SSL_CERT_FILE=/etc/ssl/cert.pem       # python.org Python on macOS has no CA bundle
cp -r demo/sample_app /tmp/billing && cd /tmp/billing && git init -q && git add -A && git commit -qm demo
```

`demo/sample_app` is a small billing service with fake secrets of every class we handle: a DB password inside
a URL, a Stripe live key, an internal IP, an on-call person (name, personal email, phone), next to things that
look secret but are not (a build hash, a role mailbox, a public status page).

## 1. What the LLM would see (30 s)

```bash
python3 ~/Projects/Elwind/demo/elwind_wrap.py --project /tmp/billing --dry-run --keep
```

Show the list of masked values (only the first characters are printed), then open the shadow copy:
`DB_URL = "postgres://billing:<SECRET_3>@..."`, `STRIPE_KEY = "<SECRET_4>"`, but `BUILD_SHA` is untouched.
Say: rules propose candidates, the uncertain ones go to Mellum2 with the line as context, the mapping never
leaves the machine.

## 2. An agent works on it (90 s)

```bash
python3 ~/Projects/Elwind/demo/elwind_wrap.py --project /tmp/billing --edit app/config.py --keep \
  "Raise the DB timeout to 30 seconds and add a retry with backoff to db_client()"
git -C /tmp/billing diff
```

- Line `request sent: ... N placeholders, 0 real values` = proof that nothing real went out
  (`outbox/request.txt` in the kept folder is the exact request).
- `git diff`: the agent's change is in the real project and the real DB URL / key are back, byte for byte.
- The built-in agent always uses Mellum2 (the challenge allows no other model). Do not set `LLM_URL`, `LLM_KEY`
  or `LLM_MODEL`: they no longer exist, and in the pitch only `MELLUM_KEY` is set.

## 3. Inside JetBrains Air (60 s, bonus)

`~/.jetbrains/acp.json` (Air: agent selector -> Add ACP Agent):

```json
{"Elwind": {"command": "python3", "args": ["/Users/<you>/Projects/Elwind/acp/elwind_acp.py"],
            "env": {"MELLUM_KEY": "<team key>", "SSL_CERT_FILE": "/etc/ssl/cert.pem"}}}
```

Open `/tmp/billing` in Air, pick the Elwind agent, type:
"Raise the DB timeout to 30. The admin password is password=Zt8kq2Lmv0pQ".
Air shows three steps: *sanitizing workspace* (N values masked, also the password you just typed),
*downstream agent* (sees only the shadow copy), *restoring 1 changed file*. The answer comes back with real values.

## Numbers to say (keep current)

| What | Value | Source |
|---|---|---|
| Starter baseline (regex) | 29.85 | full dev, offline |
| Our rules, offline | see `docs/SCORE_HISTORY.md` | val split |
| Rules + Mellum2 | 77.61 -> 83.69 on the same 5 repos (rules v1) | `mellum_usage.tsv` |
| Mellum2 cost | ~23k tokens per repo, 15-95 s per repo | same run |

## If something breaks

- `CERTIFICATE_VERIFY_FAILED`: export `SSL_CERT_FILE=/etc/ssl/cert.pem`.
- Mellum2 slow or 429: `VG_OFFLINE=1` runs rules + routing only; the demo still works.
- Tests without any key: `python3 tools/tests/test_acp.py`.
