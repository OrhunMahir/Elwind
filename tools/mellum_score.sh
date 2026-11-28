#!/bin/sh
# Mellum2 measurement on a fixed sample, with response cache and token accounting (see MELLUM_BUDGET.md).
# Humans only. usage: tools/mellum_score.sh <who> "<what>" [sample=5] [seed=1] [bench=bench/dev]
#   MELLUM_NO_CACHE=1                ask Mellum2 again instead of using results/mellum_cache/
#   MELLUM_TOKEN_CAP=N               hard token limit for this run (default 100000; above 200000 needs
#                                    MELLUM_CAP_OVERRIDE=1). Past it no more requests, the rules decide.
#   tools/mellum_score.sh --budget   only show what is left of the budget (no key, no calls)
set -e
budget=2000000
ledger=${MELLUM_LEDGER:-mellum_usage.tsv}
remaining() {
  used=$(awk -F'\t' 'NR > 1 && $11 != "" {u = $11} END {print u + 0}' "$ledger")
  echo "budget: used $used, remaining $((budget - used)) of $budget tokens (logged runs only)"
}
if [ "$1" = "--budget" ]; then remaining; exit 0; fi
who=$1; what=$2; sample=${3:-5}; seed=${4:-1}; bench=${5:-bench/dev}
[ -n "$who" ] && [ -n "$what" ] || { sed -n '3,7p' "$0"; exit 2; }
cap=${MELLUM_TOKEN_CAP:-100000}
case "$cap" in ''|*[!0-9]*) echo "MELLUM_TOKEN_CAP must be a whole number of tokens"; exit 2;; esac
[ "$cap" -gt 0 ] || { echo "MELLUM_TOKEN_CAP must be > 0 (a run without a cap is not allowed)"; exit 2; }
if [ "$cap" -gt 200000 ] && [ "$MELLUM_CAP_OVERRIDE" != 1 ]; then
  echo "MELLUM_TOKEN_CAP=$cap is above 200000; set MELLUM_CAP_OVERRIDE=1 if Orhun agreed to that"; exit 2
fi
[ -n "$MELLUM_KEY" ] || { echo "MELLUM_KEY not set (see MELLUM_BUDGET.md)"; exit 1; }
remaining
[ "$used" -lt "$budget" ] || { echo "budget used up, not running"; exit 1; }

mkdir -p results
tmp=$(mktemp -d); log=$tmp/usage.jsonl; : > "$log"
rep=results/mellum_$(date +%m%d_%H%M%S).json
cache=results/mellum_cache
[ -z "$MELLUM_NO_CACHE" ] || cache=$tmp/cache
proxy=
# Runs on every exit, so tokens spent by a failed or interrupted run are logged too.
finish() {
  status=$?
  trap - EXIT INT TERM
  if [ -n "$proxy" ]; then kill "$proxy" 2>/dev/null || true; wait "$proxy" 2>/dev/null || true; fi
  python3 - "$log" "$rep" "$ledger" "$who" "$what" "$sample" "$seed" "$cap" "$tmp/gateway.log" <<'PY' || status=1
import json, sys, datetime, csv, os, collections
log, rep, ledger, who, what, sample, seed, cap, gwlog = sys.argv[1:]
# per-candidate outcome counts (kind | rules decision | Mellum2 answer), summed over repos; no values
tally = collections.Counter()
if os.path.exists(gwlog):
    for line in open(gwlog, errors="replace"):
        if line.startswith("[elwind] mellum verdicts "):
            tally.update(json.loads(line[len("[elwind] mellum verdicts "):]))
req = hits = pt = ct = capped = 0
for line in open(log):
    u = json.loads(line)
    if u.get("cached"):
        hits += 1
        continue
    if u.get("capped"):
        capped += 1
        continue
    req += 1; pt += u.get("prompt_tokens", 0); ct += u.get("completion_tokens", 0)
s = json.load(open(rep))["summary"] if os.path.exists(rep) else None
if capped:
    what += f" (cap {cap} reached, {capped} requests not sent)"
    print(f"token cap {cap} reached: {capped} requests not sent, the rules decided those candidates")
if s is None:
    print("run failed, see results/mellum_last.log")
    if not req:
        sys.exit(0)
rows = list(csv.reader(open(ledger), delimiter="\t"))
cum = int(rows[-1][10]) if len(rows) > 1 else 0
row = [f"{datetime.datetime.now():%m-%d %H:%M}", who, what if s else what + " (FAILED RUN)", sample, seed,
       str(s["repos"]) if s else "0", str(req), str(pt), str(ct),
       str(pt + ct), str(cum + pt + ct), str(s["score"]) if s else "-"]
open(ledger, "a").write("\t".join(row) + "\n")
if tally:
    vt = os.path.join(os.path.dirname(ledger) or ".", "mellum_verdicts.tsv")
    if not os.path.exists(vt):
        open(vt, "w").write("date\twho\twhat\tsample\tseed\tcounts (kind|rules decision|answer)\n")
    open(vt, "a").write("\t".join([row[0], who, row[2], sample, seed, json.dumps(dict(sorted(tally.items())))]) + "\n")
    by = collections.Counter()
    for k, n in tally.items():
        by[k.rsplit("|", 1)[1]] += n
    print("verdicts: " + "  ".join(f"{a} {by[a]}" for a in ("SECRET", "SAFE", "UNSURE", "none", "not_asked") if by[a])
          + f"  (per kind in {vt})")
if s:
    print(f"score {s['score']}  recall {s['recall_weighted']}  precision {s['decoy_precision']}")
print(f"requests {req}  cache hits {hits}  tokens {pt+ct} (cap {cap})")
PY
  remaining
  rm -rf "$tmp"
  exit "$status"
}
trap finish EXIT
trap 'exit 130' INT TERM

echo "token cap for this run: $cap"
python3 tools/mellum_cache.py --cache "$cache" --usage "$log" --port-file "$tmp/port" --token-cap "$cap" \
  --upstream "${MELLUM_URL:-https://tum-hackathon-api.labs.jb.gg}" &
proxy=$!
i=0
while [ ! -s "$tmp/port" ]; do
  i=$((i + 1))
  if [ "$i" -gt 50 ] || ! kill -0 "$proxy" 2>/dev/null; then echo "cache proxy did not start"; exit 1; fi
  sleep 0.1
done
# The proxy counts the tokens. The gateway talks to it instead of Mellum2.
unset MELLUM_USAGE_LOG
MELLUM_LOG="$tmp/gateway.log" MELLUM_URL="http://127.0.0.1:$(cat "$tmp/port")" NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost \
  python3 organizers/score.py --bench "$bench" --sample "$sample" --seed "$seed" --jobs 1 \
  --gateway "python3 gateway/gateway.py ${MELLUM_GATEWAY_ARGS:---mellum}" --report "$rep" \
  > /dev/null 2> results/mellum_last.log
