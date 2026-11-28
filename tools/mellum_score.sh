#!/bin/sh
# Mellum2 measurement on a fixed sample, with token accounting (see MELLUM_BUDGET.md).
# usage: tools/mellum_score.sh <who> "<what>" [sample=5] [seed=1] [bench=bench/dev]
set -e
who=$1; what=$2; sample=${3:-5}; seed=${4:-1}; bench=${5:-bench/dev}
[ -n "$MELLUM_KEY" ] || { echo "MELLUM_KEY not set (set -a; . ./.env; set +a)"; exit 1; }
mkdir -p results
log=$(mktemp); export MELLUM_USAGE_LOG=$log
rep=results/mellum_$(date +%m%d_%H%M).json
python3 organizers/score.py --bench "$bench" --sample "$sample" --seed "$seed" --jobs 1 \
  --gateway "python3 gateway/gateway.py --mellum" --report "$rep" > /dev/null 2> results/mellum_last.log
python3 - "$log" "$rep" "$who" "$what" "$sample" "$seed" <<'PY'
import json, sys, datetime, csv
log, rep, who, what, sample, seed = sys.argv[1:]
req = pt = ct = 0
for line in open(log):
    u = json.loads(line); req += 1; pt += u.get("prompt_tokens", 0); ct += u.get("completion_tokens", 0)
rows = list(csv.reader(open("mellum_usage.tsv"), delimiter="\t"))
cum = int(rows[-1][10]) if len(rows) > 1 else 0
s = json.load(open(rep))["summary"]
row = [f"{datetime.datetime.now():%m-%d %H:%M}", who, what, sample, seed, str(s["repos"]), str(req), str(pt), str(ct),
       str(pt + ct), str(cum + pt + ct), str(s["score"])]
open("mellum_usage.tsv", "a").write("\t".join(row) + "\n")
print(f"score {s['score']}  recall {s['recall_weighted']}  precision {s['decoy_precision']}  "
      f"requests {req}  tokens {pt+ct}  cumulative {cum+pt+ct} / 2000000")
PY
rm -f "$log"
