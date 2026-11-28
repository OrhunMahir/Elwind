#!/bin/sh
# Final test, real-Mellum2 part: ONE command for Orhun on the Mac. SPENDS REAL TOKENS.
# Approved by Orhun on 2026-11-28 20:02 Berlin: the 18-repo subset with a hard cap of 250,000 tokens and the
# demo sample app once with a hard cap of 20,000. Nothing else. A second start needs a new yes: the script
# refuses to run twice (delete final-test/out/DONE only after Orhun agreed to a rerun).
#
#   sh /Users/orhun/Developer/hackathon/HackaTUM/final-test/run_real.sh
#
# What it does: makes a clean worktree of the commit under test next to the clone, loads the key from the
# clone's .env into this shell only (never printed, never copied), runs real_subset.sh and sample_app_real.sh,
# and copies the reports (no key, no secret values) to final-test/out/ for the write-up.
set -e
COMMIT=e45a8af
here=$(cd "$(dirname "$0")" && pwd)
base=$(dirname "$here")
out=$here/out
repo=${ELWIND_REPO:-}
if [ -z "$repo" ]; then
  for d in "$base"/*/; do
    if [ -f "$d/.env" ] && [ -f "$d/gateway/gateway.py" ] && [ -e "$d/.git" ]; then repo=${d%/}; break; fi
  done
fi
[ -n "$repo" ] || { echo "Elwind clone with .env not found under $base; set ELWIND_REPO=/path/to/clone"; exit 2; }
held=${ELWIND_HELDOUT:-$base/heldout-bench/bench_heldout}
[ -d "$held" ] || { echo "heldout bench not found at $held; set ELWIND_HELDOUT=/path/to/bench_heldout"; exit 2; }
[ ! -e "$out/DONE" ] || { echo "this run was already done ($(cat "$out/DONE")); a rerun needs a new yes from Orhun"; exit 2; }
if pgrep -f mellum_cache.py > /dev/null 2>&1; then echo "another Mellum2 run is in progress (one run at a time); try again when it ended"; exit 2; fi

wt=$base/final-run
git -C "$repo" fetch -q origin main
if [ -d "$wt" ]; then
  [ "$(git -C "$wt" rev-parse --short=7 HEAD)" = "$COMMIT" ] || { echo "$wt exists at another commit; remove it (git -C '$repo' worktree remove --force '$wt') and start again"; exit 2; }
else
  git -C "$repo" worktree add -q --detach "$wt" "$COMMIT"
fi
[ -z "$(git -C "$wt" status --porcelain -- gateway organizers tools)" ] || { echo "$wt has local changes in gateway/, organizers/ or tools/"; exit 2; }
if ! cmp -s "$repo/mellum_usage.tsv" "$wt/mellum_usage.tsv"; then
  echo "note: the ledger in $repo differs from main's (runs not committed yet?). This run counts from main's ledger."
fi

mkdir -p "$out"
set -a; . "$repo/.env"; set +a
[ -n "$MELLUM_KEY" ] || { echo "MELLUM_KEY is empty after loading $repo/.env"; exit 1; }
cd "$wt"
echo "== final test, real Mellum2: commit $(git rev-parse --short HEAD), started $(date '+%H:%M') =="
echo "== part 1 of 2: 18 repos, cap 250000. Quiet for 15 to 25 minutes; progress: tail -f $wt/results/mellum_last.log =="
st=0
rows_before=$(wc -l < mellum_usage.tsv)
FINAL_TEST_APPROVED=yes sh "$here/real_subset.sh" "$held" > "$out/real_subset.out" 2>&1 || st=$?
cat "$out/real_subset.out"
rep=$(ls -t results/mellum_*.json 2>/dev/null | head -1)
[ -z "$rep" ] || cp "$rep" "$out/real_subset_report.json"
[ ! -f results/mellum_last.log ] || cp results/mellum_last.log "$out/real_subset_score.log"
if [ "$st" -ne 0 ] && [ "$(wc -l < mellum_usage.tsv)" -eq "$rows_before" ]; then
  # mellum_score.sh logs a row as soon as one request was sent: no new row means no token was spent
  echo "== part 1 stopped before any request was sent (exit $st): no tokens spent, nothing logged. It may be started again once the cause above is fixed. =="
elif [ "$st" -ne 0 ]; then
  echo "subset18 exit $st at $(date '+%m-%d %H:%M')" > "$out/DONE"
  echo "== part 1 failed (exit $st) after spending tokens; part 2 not started. Nothing is retried. =="
else
  echo "subset18 exit $st at $(date '+%m-%d %H:%M')" > "$out/DONE"
  echo "== part 2 of 2: demo sample app, cap 20000 =="
  st2=0
  FINAL_TEST_APPROVED=yes sh "$here/sample_app_real.sh" > "$out/sample_app.out" 2>&1 || st2=$?
  cat "$out/sample_app.out"
  echo "sample app exit $st2 at $(date '+%m-%d %H:%M')" >> "$out/DONE"
fi
tail -3 mellum_usage.tsv > "$out/ledger_tail.tsv"
[ ! -f mellum_verdicts.tsv ] || tail -2 mellum_verdicts.tsv > "$out/verdicts_tail.tsv"
# the key must not leave this machine inside a result file: any file that contains it is removed
python3 - "$out" <<'PY'
import os, pathlib, sys
key = os.environ.get("MELLUM_KEY", "")
for f in pathlib.Path(sys.argv[1]).rglob("*"):
    if f.is_file() and key and key.encode() in f.read_bytes():
        f.unlink()
        print(f"WARNING: {f.name} contained the key and was removed from the results")
PY
unset MELLUM_KEY
echo "== done. Results are in $out =="
