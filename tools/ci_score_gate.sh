#!/bin/sh
# Offline score gate: the val score of <head-dir> must not be lower than that of <base-dir>.
# usage: tools/ci_score_gate.sh <base-dir> [head-dir]     (no head-dir: only measure and print base)
# Scorer, data and split always come from <base-dir>, so a PR cannot move its own goalposts.
# SCORE_OK=1 reports a drop without failing (PR label 'score-ok').
set -e
base=$(cd "$1" && pwd)
head=
if [ -n "$2" ]; then head=$(cd "$2" && pwd); fi
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export PYTHONHASHSEED=0
unset MELLUM_KEY MELLUM_URL # offline: rules only
(cd "$base" && python3 tools/split.py >/dev/null)

measure() { # <dir> <name> -> prints the score
  python3 "$base/organizers/score.py" --bench "$base/bench/splits/val" \
    --gateway "python3 '$1/gateway/gateway.py'" --jobs "$(getconf _NPROCESSORS_ONLN)" \
    --report "$tmp/$2.json" >/dev/null 2>"$tmp/$2.log" || { tail -5 "$tmp/$2.log" >&2; return 1; }
  python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["summary"]
print(sys.argv[2], {k: d[k] for k in ("score","recall_weighted","decoy_precision","integrity")}, file=sys.stderr)
print(d["score"])' "$tmp/$2.json" "$2"
}

main=$(measure "$base" main)
if [ -z "$head" ]; then echo "$main"; exit 0; fi
new=$(measure "$head" pr)
msg="offline val score: main $main, this PR $new"
echo "$msg"
if [ -n "$GITHUB_STEP_SUMMARY" ]; then echo "$msg" >> "$GITHUB_STEP_SUMMARY"; fi
if python3 -c 'import sys; sys.exit(float(sys.argv[2]) < float(sys.argv[1]))' "$main" "$new"; then exit 0; fi
if [ "$SCORE_OK" = 1 ]; then echo "score dropped; allowed by the score-ok label"; exit 0; fi
echo "FAIL: the offline val score dropped. Fix it, or label the PR 'score-ok' if the drop is intended." >&2
exit 1
