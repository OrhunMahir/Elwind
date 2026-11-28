#!/bin/sh
# Batu's check: demo/sample_app once through real Mellum2. Does it say SECRET for the gray-zone DB password?
# SPENDS REAL TOKENS: estimate 2k-6k (1 docs call + 1 value), hard cap 20000 (the proxy reserves a request's
# worst case, about 9k, before sending it; a lower cap would refuse the second request).
# Run on the Mac, repo root, key loaded (set -a; . ./.env; set +a). Appends one row to mellum_usage.tsv.
#
#   FINAL_TEST_APPROVED=yes sh sample_app_real.sh
set -e
[ "$FINAL_TEST_APPROVED" = yes ] || { echo "not approved: set FINAL_TEST_APPROVED=yes once Orhun said yes to this run"; exit 2; }
[ -n "$MELLUM_KEY" ] || { echo "MELLUM_KEY not set (see MELLUM_BUDGET.md)"; exit 1; }
[ -f tools/mellum_cache.py ] || { echo "run from the repo root"; exit 2; }
ledger=${MELLUM_LEDGER:-mellum_usage.tsv}
cap=${MELLUM_TOKEN_CAP:-20000}
tmp=$(mktemp -d); log=$tmp/usage.jsonl; : > "$log"
proxy=
finish() {
  status=$?
  trap - EXIT INT TERM
  if [ -n "$proxy" ]; then kill "$proxy" 2>/dev/null || true; wait "$proxy" 2>/dev/null || true; fi
  python3 - "$log" "$ledger" "$tmp/verdicts.json" "$tmp/map.json" "${FINAL_TEST_WHO:-orhun}" "$(git rev-parse --short HEAD 2>/dev/null)" <<'PY' || status=1
import csv, datetime, json, os, sys
log, ledger, vfile, mfile, who, commit = sys.argv[1:]
req = pt = ct = capped = 0
for line in open(log):
    u = json.loads(line)
    if u.get("capped"):
        capped += 1
    elif not u.get("cached"):
        req += 1; pt += u.get("prompt_tokens", 0); ct += u.get("completion_tokens", 0)
answers = "no verdict file (the Mellum2 layer did not run)"
if os.path.exists(vfile):
    rows = json.load(open(vfile))["rows"]
    src = "demo/sample_app"
    out = []
    for r in rows:
        text = open(os.path.join(src, r["file"]), encoding="utf-8", errors="surrogateescape").read()
        line = text.count("\n", 0, r["start"]) + 1
        out.append(f"{r['file']}:{line} answer={r['answer']} masked={r['masked']}")
    answers = "; ".join(out) or "no gray-zone candidate"
print("gray zone:", answers)
print(f"requests {req}  tokens {pt + ct} (prompt {pt}, completion {ct})" + (f"  CAP REACHED, {capped} not sent" if capped else ""))
if req:
    rows = list(csv.reader(open(ledger), delimiter="\t"))
    cum = int(rows[-1][10]) if len(rows) > 1 else 0
    what = f"demo sample app once, gray-zone DB password: {answers} (main {commit})"
    row = [f"{datetime.datetime.now():%m-%d %H:%M}", who, what, "-", "-", "1", str(req), str(pt), str(ct),
           str(pt + ct), str(cum + pt + ct), "-"]
    open(ledger, "a").write("\t".join(row) + "\n")
    print(f"logged to {ledger}: cumulative {cum + pt + ct}")
PY
  rm -rf "$tmp"
  exit "$status"
}
trap finish EXIT
trap 'exit 130' INT TERM
python3 tools/mellum_cache.py --cache "$tmp/cache" --usage "$log" --port-file "$tmp/port" --token-cap "$cap" \
  --upstream "${MELLUM_URL:-https://tum-hackathon-api.labs.jb.gg}" &
proxy=$!
i=0
while [ ! -s "$tmp/port" ]; do
  i=$((i + 1))
  if [ "$i" -gt 50 ] || ! kill -0 "$proxy" 2>/dev/null; then echo "cache proxy did not start"; exit 1; fi
  sleep 0.1
done
unset MELLUM_USAGE_LOG
MELLUM_URL="http://127.0.0.1:$(cat "$tmp/port")" MELLUM_VERDICTS_OUT="$tmp/verdicts.json" \
  NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost \
  python3 gateway/gateway.py --mellum sanitize --in demo/sample_app --out "$tmp/out" --map "$tmp/map.json" 2> "$tmp/gw.err" \
  || { tail -5 "$tmp/gw.err"; exit 1; }
grep -E "^\[elwind\] (mellum|context)" "$tmp/gw.err" | grep -v "verdicts" || true
