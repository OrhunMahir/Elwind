# Elwind live demo (runbook)

Goal for the jury: a real agent fixes code in a project full of secrets, and nothing sensitive ever leaves
the laptop. Three parts, about 3 minutes. Practise with `--fake` (no Mellum2 tokens).

## Pitch order: the presenter page first, then Air

One command, one window, two tabs (Live demo and Proof), one server:

```bash
python3 demo/elwind_view.py --fake   # rehearsal: local stand-in LLM, no key, 0 Mellum2 tokens
python3 demo/elwind_view.py          # live: MELLUM_KEY from the repo .env (Mellum2 judge + LLM call); agree it with Orhun, log it
```

Opens http://127.0.0.1:8765 (the next free port if that one is busy; the terminal prints the real one).
Nothing on the page comes from the network, so it looks the same with Wi-Fi off.

Keys: `1` Live demo, `2` Proof. In the Live demo: → / Space / Enter / PageDown forward, ← / PageUp back, a second press
skips a running animation. Typing in the task box does not advance; Enter does. In Proof: ← / → switch the editor tabs.

**Live demo, seven steps** (editor in the middle, Elwind Vault on the right, the agent at the bottom):

| Step | What the jury sees |
|---|---|
| 1 Task | the file as it is, and the request a developer would type |
| 2 Find | a scan line runs over the file, every secret gets a red squiggle and its category |
| 3 Mask (press) | each secret becomes a blue `<SECRET_n>`, top to bottom; the vault fills, grouped by category |
| 4 Prompt (press) | the typed password is caught too: "You typed" with the squiggle, "Sent as" with the placeholder |
| 5 Request | exactly what the LLM got, checked: all real values searched in the request, found 0 |
| 6 Restore (press) | the model's edit with placeholders, changed lines marked green, then the real values back |
| 7 Re-read (press) | turn 2: the agent opens the file again and gets a fresh masked copy, the new password too |

The vault reveals one value at a time with Touch ID (or a click where there is none), visible for 10 s, copy only
inside that window. The agent window names the same three steps the ACP agent shows in Air. The top bar says
`rehearsal · 0 Mellum2 tokens spent` or `live · Mellum2 · N tokens this run` (measured, not estimated).

**Proof tab**: the file of the run you just saw (same placeholders as the Live demo), in three editor tabs
(original, what the model gets, restored), plus *paste your own*: any code, masked by the real gateway offline.
*Who decided* lists every value the rules looked at: rule and score, masked by the rules, dropped, or the gray zone
(amber), with Mellum2's real answer after a live run (`secret`, `not a secret`, `no answer: masked`). Values only
show their first characters. Right side: the scores from `demo/pitch_scores.json` (update the numbers there) and
the team's Mellum2 budget. The Proof path never calls Mellum2 and starts its gateway without the key.

`python3 demo/pitch_panel.py` still serves the Proof tab alone (port 8790, fully offline), e.g. on a second laptop.

Works on a copy of `demo/sample_app`, so nothing needs resetting. Then show the same flow in JetBrains Air
(section 3 / `acp/README.md`). Sections 1 and 2 (the terminal wrapper) are optional, a backup if the browser fails.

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
`DB_URL = "postgres://billing:<SECRET_n>@<SECRET_m>:5432/..."`, `STRIPE_KEY = "<SECRET_k>"`, but `BUILD_SHA` is
untouched. `.git`, `node_modules` and the like are never scanned or sent. The final answer is printed with the real
(fake) values restored, so it is fine on the projector only because the sample's values are fake.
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
- The built-in agent uses Mellum2 too, so the demo needs one key (only the gateway is limited to Mellum2 by the
  rules). `LLM_URL`, `LLM_KEY` and `LLM_MODEL` no longer exist; in the pitch only `MELLUM_KEY` is set.

## 3. Inside JetBrains Air (60 s, bonus)

Set it up as in [`acp/README.md`](../acp/README.md): the launcher `acp/elwind-acp` in `~/.jetbrains/acp.json`
(`agent_servers`), the key in `~/.elwind/acp.env`, never in acp.json. For rehearsal pick *Elwind (offline rehearsal)*.

Open `/tmp/billing` in Air, pick the Elwind agent, type:
"Raise the DB timeout to 30. The admin password is password=Zt8kq2Lmv0pQ".
Air shows three steps: *sanitizing workspace* (N values masked, also the password you just typed),
*downstream agent* (sees only the shadow copy), *restoring 1 changed file*, plus a *Hold on* notice because the
message held a password. The answer comes back with real values.

## Numbers to say (keep current)

| What | Value | Source |
|---|---|---|
| Starter baseline (regex) | 29.85 | full dev, offline |
| Our rules, offline | see `docs/SCORE_HISTORY.md` | val split |
| Rules + real Mellum2, sample 5 | 95.53 (rules v46, router band HI 0.92) | `mellum_usage.tsv` 11-28 14:49 |
| Mellum2 cost | ~10k tokens per repo (50,111 tokens for 5 repos) | same run |
| All numbers on the Proof tab | `demo/pitch_scores.json` | each with its source |

## If something breaks

- `CERTIFICATE_VERIFY_FAILED`: export `SSL_CERT_FILE=/etc/ssl/cert.pem`.
- Mellum2 slow or 429: restart with `python3 demo/elwind_view.py --fake` (local stand-in LLM, 0 tokens). `VG_OFFLINE=1`
  only stops the gray-zone questions; the agent's edit still goes to Mellum2 (the top bar then says so).
- Tests without any key: `python3 tools/tests/test_acp.py`.
