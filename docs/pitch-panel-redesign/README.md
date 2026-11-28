# Pitch panel redesign: the IDE look, as one program

Status: Saturday 28.11, evening. **Built (way 2, one server)**: `python3 demo/elwind_view.py [--fake]` serves one page
with both tabs; `demo/pitch_panel.html` is gone, `demo/pitch_panel.py` is the Proof backend (and still serves the
Proof tab alone). Runbook: `docs/DEMO.md`. Open points of 6.8, as decided: way 2; one server; "paste your own" is a
fourth editor tab in Proof; the start command stays `demo/elwind_view.py`. Still open from 6.7: one live run with
the real key (Orhun), and the projector check. The rest of this file is the brief it was built from.

## 1. Where we stand

- The first pitch panel (`demo/pitch_panel.py`, PR #59) works, but Orhun was not happy with how it looks. He
  reviewed several designs and picked the **IDE look**: the panel as an editor window.
- Today the browser part of the pitch is two programs: the live demo page (`demo/elwind_view.py`, port 8765)
  and the pitch panel (port 8790). We want **one window with two tabs: Live demo and Proof**.
- There are two ways to get there. **We lean towards way 2 (full merge)**. Way 1 (embed) is the fallback.
  Both are in this folder so they can be compared.
- Way 2 rewrites Batu's demo page, so it is final only when Batu agrees.
- The ACP agent in JetBrains Air is not part of this. It runs inside Air and stays as it is.

## 2. Look at it first

Open the mockups in a browser (plain HTML files, no server needed; the tabs are links between the files):

```bash
open docs/pitch-panel-redesign/mockups/way2-live-request.html    # then click "Proof" and the three editor tabs
```

| What | Picture | Mockup |
|---|---|---|
| Way 2, Live demo tab (step 5 of 7, "Request") | [img/way2-live.png](img/way2-live.png) | [mockups/way2-live-request.html](mockups/way2-live-request.html) |
| Way 1, Live demo tab (the current page under the shared bar) | [img/way1-live.png](img/way1-live.png) | [mockups/way1-live-embed.html](mockups/way1-live-embed.html) |
| Proof tab, what the model gets | [img/proof.png](img/proof.png) | [mockups/proof.html](mockups/proof.html) |
| Proof tab, original | [img/proof-original.png](img/proof-original.png) | [mockups/proof-original.html](mockups/proof-original.html) |
| Proof tab, restored | [img/proof-restored.png](img/proof-restored.png) | [mockups/proof-restored.html](mockups/proof-restored.html) |

The way 1 mockup is the only one that needs something running, because it embeds the real demo page:

```bash
python3 demo/elwind_view.py --fake --no-browser    # rehearsal mode: no key, no tokens
open docs/pitch-panel-redesign/mockups/way1-live-embed.html
```

**Way 2, Live demo tab.** Batu's seven steps in the IDE look: step bar on top, the headline of the step, the file
in the editor, the vault as the right tool window, the agent as the bottom tool window.

![Way 2, Live demo tab](img/way2-live.png)

**Way 1, Live demo tab.** The same top bar, and under it the current demo page, untouched, in an iframe.

![Way 1, Live demo tab](img/way1-live.png)

**Proof tab** (the same in both ways). The redesigned pitch panel: the sample file, who decided about every
value, and the measured scores.

![Proof tab](img/proof.png)

The mockups are stills drawn for 1440 x 900. The numbers in them are real: the scores come from
`demo/pitch_scores.json`, the decisions from one offline run (`gateway.py --route`) on
`demo/sample_app/app/config.py`, and the way 1 picture is a screenshot of the real page in rehearsal mode.
The way 2 Live demo tab is a drawing; no code for it exists yet.

## 3. The two ways

| | Way 1: embed | Way 2: full merge |
|---|---|---|
| What the jury sees | One window, two tabs. The Live demo tab keeps today's dark navy look, the Proof tab has the IDE look. | One window, two tabs, one look everywhere. |
| Demo page (`elwind_view.html`) | Not touched. | Rewritten in the IDE look. The flow, the texts and the backend stay. |
| Pitch panel (`pitch_panel.html`) | Rewritten in the IDE look (this is the Proof tab). | The same. |
| Servers | Two, as today, started by one command. | One (or two behind one command, see 6.2). |
| Work | Small. | Clearly more: the whole demo page markup and CSS. |
| Risk | The two tabs do not match. Keyboard focus needs one click (see 6.5). | A rehearsed, working page is rewritten the night before the pitch. |
| Mellum key | Stays in the demo page's process only. | Must be kept out of the Proof code path by hand (see 6.5). |

Way 2 is the better result. Way 1 is what we show if way 2 is not rehearsed in time. Section 6.2 orders the
work so that way 1 falls out on the way to way 2, without extra work.

## 4. Why this design

The jury scores the demo on: a live demo in front of a real agent, how Mellum2 is used, how ready it is for
real use, and how clearly we explain what we do and why. Running as an ACP agent in JetBrains Air is a bonus.

| Element | What it answers |
|---|---|
| An editor window with squiggles under secrets | "Ready for real use": it looks like the tool the jury uses all day, in JetBrains colours. |
| "Who decided" table, gray-zone row in amber | "How is Mellum2 used": rules decide almost everything, Mellum2 gets only the gray zone, with the token cost. |
| Status bar: `0 real values sent`, `restore round trip exact` | The claim, measured on every run, always on screen. |
| Proof tool window: score, held-out sets, token budget | The number the track is scored on, plus the sets the rules were never tuned on. |
| Three steps of the Air agent, named the same in both tabs | Ties the browser demo to the Air demo that follows it. |

## 5. Design rules

These come from Orhun's review of the first panel and of the first round of designs. Please keep them.

1. **Color only where it means something.** Everything else is gray.

   | Color | Meaning | Value |
   |---|---|---|
   | Red | a real secret, still in the text | `#F75464` (wavy underline, background `rgba(247,84,100,.13)`) |
   | Blue | a placeholder | text `#A9C7FF` on `rgba(107,155,250,.20)`; links and marks `#6B9BFA`; active tab and primary button `#3574F0` |
   | Amber | gray zone, the part Mellum2 is asked about; also "local only" on the vault | `#F2C55C` |
   | Green | checked and fine: 0 leaked, restored | `#5FB865` (restored value background `rgba(95,184,101,.18)`) |

   Note: the current demo page shows placeholders in green. In this design placeholders are blue and green
   means "verified". Use one meaning per color in both tabs.
2. **No filled color tiles, no giant number inside a colored box.** One large number per screen at most, as
   plain text (the score in the Proof tab, the two counters in the Live demo tab).
3. **Flat surfaces and 1 px borders**, like an IDE: no gradients, no glow, no drop shadows, corner radius 3 to 6 px.
4. **Every number on screen is measured.** Scores are read from `demo/pitch_scores.json`, counts come from the
   run. Nothing is typed into the HTML.

Surfaces and text:

| Token | Value | Used for |
|---|---|---|
| editor | `#1E1F22` | editor background, active tab |
| chrome | `#2B2D30` | bars, tool windows, status bar |
| border | `#3C3F45` | every divider, 1 px |
| text | `#DFE1E5` | main text |
| muted | `#A4A9B2` | labels, secondary text |
| line numbers | `#7D828B` | gutter, dotted underline of "looks secret but is not" |
| syntax | keyword `#CF8E6D`, string `#6AAB73`, comment `#8A8F98`, number `#2AACB8`, docstring `#7A9A80` | code |

Sizes in the mockups (at 1440 x 900): top bar 42 px, step bar 52 px, headline row 104 px, editor tabs 44 px,
breadcrumb row 30 px, right tool window 400 px wide, status bar 30 px. Code is 16.5 px with line height 1.88,
UI text 12.5 to 14.5 px, the step headline 31 px, the score 72 px. Fonts: Inter and JetBrains Mono.

Two warnings about sizes and fonts:

- The mockups are **denser than the current demo page** (18 px text, 21 px code). Check from the back of a room.
  The layout has to survive browser zoom of 110 to 125 %, so build it with flex and let the editor area take
  the rest; only the bars have fixed heights.
- The mockup files load the two fonts from Google Fonts. **The real page must not load anything from the
  network.** Use the font stacks the current pages already use
  (`-apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif` and
  `"JetBrains Mono", ui-monospace, Menlo, monospace`).

The mockup HTML uses inline styles on every element because it was exported from the design tool. Take the
measures and colors from it, not the markup.

## 6. Guidelines for Batu

### 6.1 Rules that do not change

All of `AGENTS.md` and `docs/HANDOFF_GEMINI.md` section 2 apply. The ones this work touches:

- Mellum2 is the only model, and the stand-in LLM stays for `--fake` only.
- Every run with the real key costs tokens from the shared budget. Follow `MELLUM_BUDGET.md`, agree each live
  run with Orhun first and log it. Develop and rehearse with `--fake`. Coding agents never use the key and
  never read `.env`.
- The key and real values never show up on the page, in logs, in tests or in a commit. Tests use the fake
  values of `demo/sample_app`.
- Stay inside `demo/` (and `tools/tests/`, `docs/DEMO.md`). The scored image copies only `gateway/*.py` and
  `routing.json`, and nothing here may change that.
- Keep the Host and Origin check (`_local()`) on every route, old and new.
- Commits and PRs carry only your name (`git config core.hooksPath .githooks`). Small PRs, never push to `main`.

### 6.2 Suggested order (each step leaves a demo that works)

1. **Proof tab first.** Rewrite `demo/pitch_panel.html` after `mockups/proof*.html`. It is the smaller page,
   it never needs the key, and `tools/tests/test_pitch_panel.py` covers its backend. The backend needs one
   addition, see 6.4.
2. **Top bar and tokens** as one small shared block (CSS variables from section 5 plus the bar markup), so
   both pages use the same one.
3. **Re-skin the Live demo page in place.** Keep `elwind_view.py`, its routes and the state machine in
   `elwind_view.html` (`step`, `acted`, `next()`, `back()`, `act()`, the animations). Replace what draws:
   `show()`, `panel()`, `codeHtml()`, `vaultPanel()` and the CSS. Section 6.3 says where each step goes.
4. **Join them.** After step 3 both pages have the same look, so way 1 (a bar and an iframe, see
   `mockups/way1-live-embed.html`) already looks like one program. That is a good point to stop if time is short.
   A real merge into one page and one server is the last step:
   - one HTML page with both views, switched in the page, so the Live demo keeps its state when the presenter
     looks at the Proof tab and comes back;
   - one server with both sets of routes (`/api/run`, `/api/reread`, `/api/reveal`, `/api/copy`, `/api/info`
     and `/api/mask`, `/api/scores`, `/api/sample`). Read 6.5 about the key before importing one module into
     the other. Two servers behind one start command is also fine, the jury cannot tell the difference.
5. `docs/DEMO.md`: one command, the two tabs, seven steps (it still says six).

Suggested cut-off: submission and demo are Sunday 10:00. If the re-skinned Live demo tab has not gone through
all seven steps in rehearsal, and once live, by about 07:00, present the current demo page (way 1 or simply
as it is on `main`) and keep the new Proof tab. Orhun and Batu decide this together.

### 6.3 Where the seven steps go in the IDE layout

The texts are the ones the page already has. `mockups/way2-live-request.html` shows step 5.

| Step | Headline (unchanged) | Editor | Vault (right) | Agent (bottom) |
|---|---|---|---|---|
| 1 Task | A coding agent wants to see your repository. | tab `original`, no marks | empty | the task input, with the default task |
| 2 Find | Your code contains N sensitive values. | tab `original`, red squiggles and gutter marks appear, category on hover or as a small tag | empty | unchanged |
| 3 Mask (action) | Elwind replaces each one with a placeholder. | squiggles turn into blue placeholder chips top to bottom, tab changes to `what the model gets` | fills row by row, grouped by category | unchanged |
| 4 Prompt (action) | Even what you type is protected. | unchanged | the typed password is added | "You typed" with the red squiggle, then "Sent as" with the placeholder |
| 5 Request | This is everything the LLM sees. | tab `what the model gets`, widget "0 real values in this file" | full | `sanitizing workspace` and `downstream agent` checked, with the measured counts |
| 6 Restore (action) | The fix comes back, still with placeholders. Then: Elwind puts the real values back in. | tab `restored`, changed lines marked green in the gutter | unchanged | `restoring 1 changed file` checked |
| 7 Re-read (action) | Later, the agent opens config.py again. | tab `what the model gets` again, fresh placeholders | unchanged | a second turn under the first |

- The counters (`secrets protected`, `real values sent`) sit right of the headline as plain numbers, and
  again in the status bar. `real values sent` turns red with the existing warning text if `leaked` is not empty.
- The top bar shows the mode from `/api/info`: `rehearsal` or `live: Mellum2`. The mockups show the rehearsal
  wording ("offline, 0 Mellum2 tokens spent"), which is wrong for a live run.
- The vault keeps what it can do today: the eye icon, Touch ID, 10 s visible, copy inside that window.
- The animations (the scan over the file, the typing) are the liveliest part of the current page and are
  not in the stills. Keep them.
- Keys stay as they are: Right, Space, Enter, PageDown forward; Left, PageUp back; typing in the task input
  does not advance (Enter does). They should work only while the Live demo tab is shown. Add a key for switching tabs
  (for example `1` and `2`) so the presenter never needs the mouse.

### 6.4 What the Proof tab needs from the backend

Everything except the table is already in the responses:

| On screen | Source |
|---|---|
| `rules v53` chip | `/api/scores` → `version` |
| Editor, three tabs | `/api/sample` → `text`; `/api/mask` → `original`, `masked`, `spans` (`start`, `end`, `ph`, `cat`), `gray` |
| Status bar | `/api/mask` → `leaked`, `roundtrip_ok`, `ms`, `placeholders` |
| Score block | `/api/scores` → `rows[0]` (dev val: rules, mock Mellum2) and `rows[1]` (sample of 5: rules, real Mellum2). Show ranges such as `93.4–93.5` as they are. |
| Bars | `/api/scores` → first value of `rows[2]` to `rows[5]` (the last one is a "before → after" string; show the "after") |
| Mellum2 block | `/api/mask` → `mellum_items`, `mellum_tokens_est`; `/api/scores` → `mellum_budget` |

**New: one row per decision.** `mask()` in `demo/pitch_panel.py` already loops over the rule candidates
(`cands.get(rel, [])`; each has `.start`, `.end`, `.kind`, `.score`) and asks `router.route(c, rules.MASK)`
for `mask`, `ask` or `drop`, but returns only the counts. Return the rows too, for example:

```json
"decisions": [
  {"line": 4, "start": 124, "end": 136, "kinds": ["urlcred"], "score": 0.90, "route": "ask",  "ph": "<SECRET_1>", "cat": "password"},
  {"line": 5, "start": 204, "end": 238, "kinds": ["known", "assign:strong"], "score": 0.97, "route": "mask", "ph": "<SECRET_3>", "cat": "API key / token"},
  {"line": 4, "start": 128, "end": 175, "kinds": ["email"], "score": 0.30, "route": "drop", "ph": null, "cat": null}
]
```

These three rows are what `rules.detect` and the router give for the sample file today (rules v53).

- Two rules can hit the same value (the Stripe key: `known` 0.97 and `assign:strong` 0.90). Merge rows with
  the same span and keep the highest score, otherwise the table shows the key twice. The sample file gives
  9 rule hits and 8 rows: 6 masked by rules, 1 gray zone, 1 dropped.
- `ph` is found by matching the span against `spans`. A dropped candidate has none: "not masked".
- A value masked because the same value was found elsewhere (propagation in `gateway.py`) has a span but no
  rule row. Show it as "same value as line N" instead of leaving the cell empty.
- The table shows a preview of the value (first characters and dots), never the full value. The same rule as
  in the vault.
- Add an assertion for `decisions` to `tools/tests/test_pitch_panel.py`.

**Say what really happened in "Decided by".** The Proof tab runs offline (`--route`), so Mellum2 is not called
there: the rule's decision stands for the gray-zone value and it stays masked. The mockup therefore says
"Mellum2 online, rules offline" and "1 gray zone", not "decided by Mellum2". If the merged page can show a
real live run in this table, show the real verdict then: `gateway.py --mellum` writes a summary to stderr
(tokens, how many judged secret, the `[elwind] mellum verdicts` line), which `elwind_view.py` already captures.
Batu owns `mellum.py` and knows best what can be shown per value.

### 6.5 Things found while preparing this (all checked on `main` at `73b0bcb`)

1. **`demo/pitch_panel.py` deletes the key from the environment when it is imported.** The loop over `SCRUB`
   near the top removes `MELLUM_KEY`, `MELLUM_URL`, `VG_MELLUM` and `CONTEXT_MELLUM` from `os.environ` at
   module level. The live demo needs `MELLUM_KEY` in that same environment (for `gateway.py --mellum` and for
   `chat()`). If one server imports both, the live demo can lose its key depending on the import order, and
   it fails quietly: the mode line says "no key set!" and the edit does not come back. For one server, move
   that loop into the panel's `main()` and rely on `child_env()`, which already gives every gateway child of
   the Proof path an environment without the key. The Proof path then never reads the key, and
   `test_pitch_panel.py` keeps proving it.
2. The panel imports `category` from `elwind_view`, so the two modules already depend on each other in one
   direction. Keep it one direction.
3. **Both servers move to the next free port when theirs is busy** (8765 to 8784, 8790 to 8809). Anything that
   embeds or links the other page must be told the real port by the start command, or the start command must
   stop with an error when the port is taken.
4. **Embedding works, with one catch.** The demo page sends no `X-Frame-Options`, and its Host and Origin
   check passes inside an iframe; the whole flow was driven through the iframe up to the Request step. But a
   browser does not move the keyboard focus into a frame from another origin by itself: in the test the arrow
   keys did nothing until one click anywhere in the window. The mockup hands the focus to the frame on every
   click. For way 1 the presenter clicks once before starting. One page (way 2) does not have this problem.
5. **Placeholder numbers differ between the tabs today.** The Live demo numbers them across the project and
   the typed task (8 in the request, `<SECRET_1>` is the typed password). The panel masks the single file
   (7, `<SECRET_1>` is the URL password). The mockups show exactly this difference. In one program the Proof
   tab should show the run the Live demo just did, so the numbers match when the presenter switches tabs.
6. **Paste your own code is missing in the mockups.** The current panel lets the jury paste any code and see
   it masked. That is a strong "ready for real use" moment and should survive: for example a "paste your own"
   tab next to the three `config.py` tabs in the Proof editor. Not drawn yet.
7. Tests that look at the pages: `test_pitch_panel.py` expects the text `Elwind pitch panel` in the page and
   three score columns; `test_demo_view.py` expects `Elwind` in the page and the default task filled in.
   Change page and test in the same PR.

### 6.6 Fallback: way 1 as it is

If only the Proof tab gets done: start both servers, open `mockups/way1-live-embed.html` as the pattern
(top bar, iframe on `http://127.0.0.1:8765/`, the Proof tab as a link or a second iframe on the panel's port),
click once in the window, present. Nothing in `elwind_view.*` changes.

### 6.7 Done when

- [ ] `python3 tools/tests/test_pitch_panel.py`, `python3 tools/tests/test_demo_view.py` and
      `sh scripts/check-banned.sh` pass.
- [ ] With Wi-Fi off the page looks the same: no font, script or image from the network.
- [ ] Rehearsal (`--fake`): all seven steps forward and back with the keyboard only, both tabs reachable by key.
- [ ] `0 real values sent` and every other number comes from the run or from `demo/pitch_scores.json`.
- [ ] Readable on the projector at 110 to 125 % zoom without a broken layout.
- [ ] The key is not on the page, not in a log line, not reachable from the Proof code path.
- [ ] One live run with the real key, agreed with Orhun and logged in `mellum_usage.tsv`.
- [ ] `docs/DEMO.md` describes the new start command and tabs.

### 6.8 Open points, Batu's call

- Way 2 at all, or stop after step 3 of 6.2 and embed?
- One server, or two behind one start command?
- Where "paste your own code" goes (6.5, point 6).
- The name of the start command and of the merged page (the mockups only say "elwind").
