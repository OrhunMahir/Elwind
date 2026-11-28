#!/bin/sh
# Claude Code PreToolUse hook for Bash: blocks commands that break the team rules.
# Exit 2 = block; the message on stderr is shown to the agent. It matches command text, so it is
# a seatbelt against mistakes, not a sandbox.
cmd="$(python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("tool_input",{}).get("command",""))
except Exception: print("")')"
[ -n "$cmd" ] || exit 0

block() { echo "BLOCKED by team guard: $1 (see AGENTS.md and MELLUM_BUDGET.md). Do not work around this; report it if you think it is wrong." >&2; exit 2; }
has() { printf '%s' "$cmd" | grep -qiE -e "$1"; }

# The key. `.env.example` is fine.
printf '%s' "$cmd" | sed 's/\.env\.example//g' |
  grep -qiE -e '(^|[^A-Za-z0-9_.])\.env($|[^A-Za-z0-9_.-])|(^|[^A-Za-z0-9_.])\.en(v?\*|\?)' &&
  block "agents may not read, source, copy or otherwise touch .env"
has 'mellum_key'                                        && block "commands that mention MELLUM_KEY are for humans only"
has '(^|[;&|(])[[:space:]]*(printenv|env|set|export([[:space:]]+-p)?)[[:space:]]*($|[;&|)>])' &&
  block "dumping the environment can print the key"

# Mellum2 runs: the budget is shared, only a human starts them. `--budget` only reads the ledger.
has '--mellum([^_A-Za-z0-9-]|$)|--detector([[:space:]]+|=)["'\'']?mellum' &&
  block "running the Mellum2 detector (give the human the command instead)"
printf '%s' "$cmd" | sed -E 's/mellum_score\.sh[[:space:]]+--budget//g' |
  grep -qE -e '((^|[;&|(])[[:space:]]*(\.[[:space:]]+)?|(^|[[:space:]])(sh|bash|zsh|dash|source|exec|nohup|time|xargs)[[:space:]]+(-[a-z]+[[:space:]]+)*)[^[:space:];&|]*mellum_score\.sh' &&
  block "running tools/mellum_score.sh (give the human the command instead)"
has '(^|[[:space:];&|(])(curl|wget|http|https|nc)[[:space:]][^;&|]*tum-hackathon-api' && block "calling the Mellum2 API"

# The locked test split (tools/locked.py): judge only. A judge session is started by Orhun with ELWIND_JUDGE=1
# in its environment; writing ELWIND_JUDGE=1 into the command does not count.
if [ "$ELWIND_JUDGE" != 1 ]; then
  has 'locked-test|splits/test([^A-Za-z0-9_-]|$)|elwind_judge|elwind_locked_test|--judge([^A-Za-z0-9_-]|$)' &&
    block "the locked test split is for the judge only (tune on tune, validate on val)"
  has '(--split[=[:space:]]+|run\.sh[[:space:]]+)["'\'']?test(["'\'']|[[:space:];&|)]|$)' &&
    block "the locked test split is for the judge only (tune on tune, validate on val)"
fi

# Commits and main.
has 'git[^|;&]*push[^|;&]*(--force([^-]|$)|[[:space:]]-f([[:space:]]|$)|[[:space:]]\+[^[:space:]]+)' && block "force push (use --force-with-lease on your own branch only)"
has 'git[^|;&]*push[^|;&]*([[:space:]:])(main|master)([[:space:];&|]|$)' && block "push to main; open a PR"
has 'gh[[:space:]]+pr[[:space:]]+merge'                 && block "merging is the human's decision"
if has 'core\.hookspath' && ! has 'core\.hookspath[=[:space:]]+\.githooks([[:space:];&|]|$)'; then block "changing core.hooksPath disables the commit hook"; fi
has '--no-verify'                                       && block "--no-verify skips the commit hook"
has 'git[^|;&]*config[^|;&]*user\.(name|email)'         && block "changing the git identity"
has 'git[^|;&]*commit[^|;&]*--author'                   && block "--author; commits are authored by the human running you"
has 'co-authored-by:|generated with \[?claude'          && block "AI attribution is not allowed"
exit 0
