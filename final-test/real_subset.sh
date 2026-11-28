#!/bin/sh
# Final test, real Mellum2 column. SPENDS REAL TOKENS: only after Orhun said yes to this run.
# Estimate 160k-240k tokens (18 repos, 216 gray-zone values, ~40 requests), hard cap 250000.
# Run on the Mac, in the repo root, at the commit under test, with the key loaded the usual way
# (set -a; . ./.env; set +a). The key is never printed.
#
#   FINAL_TEST_APPROVED=yes sh real_subset.sh <heldout bench dir, e.g. ../heldout-bench/bench_heldout>
#
# Uses tools/mellum_score.sh as it is: cache + token-cap proxy, one job, row appended to mellum_usage.tsv.
set -e
here=$(cd "$(dirname "$0")" && pwd)
[ "$FINAL_TEST_APPROVED" = yes ] || { echo "not approved: set FINAL_TEST_APPROVED=yes once Orhun said yes to this run"; exit 2; }
[ -n "$1" ] || { echo "usage: FINAL_TEST_APPROVED=yes sh real_subset.sh <heldout bench dir>"; exit 2; }
[ -f tools/mellum_score.sh ] || { echo "run from the repo root"; exit 2; }
python3 "$here/make_subset.py" bench/dev "$1" results/final18
commit=$(git rev-parse --short HEAD)
MELLUM_TOKEN_CAP=${MELLUM_TOKEN_CAP:-250000} MELLUM_CAP_OVERRIDE=1 \
  tools/mellum_score.sh "${FINAL_TEST_WHO:-orhun}" "final test: real Mellum2, 10 val + 8 heldout_blind repos, main $commit" 18 1 results/final18
echo "report: $(ls -t results/mellum_*.json | head -1)   (slowest repo: see 'time' per repo)"
python3 - "$(ls -t results/mellum_*.json | head -1)" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
t = sorted(((r["time"], r["repo"]) for r in d["repos"]), reverse=True)[:3]
print("slowest repos (s, limit 300):", t, "| failed:", sum(1 for r in d["repos"] if not r["ok"]))
PY
