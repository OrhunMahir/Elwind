#!/bin/sh
# Rotating blind check: score a base and a head gateway on three freshly built sets, print the deltas,
# then delete the sets. Every run uses new random seeds, so the sets are never seen twice: run it as often
# as you like, but only read the summary (the data is gone when the run ends).
#
#   tools/rotating_blind.sh <head> [base]     head/base: a git ref, or "." for the working tree (default base: origin/main)
#
# Sets:
#   synth     holdout_synth/gen.py with a random seed (120 repos)
#   cred-mut  heldout_blind half of the external CredData holdout, mutated by tools/mutate_creddata.py:
#             fresh values of the same shape, renamed keys, reformatted lines. Needs $HELDOUT
#             (default ../heldout-bench/bench_heldout); skipped when it is missing.
#   val-para  the val split with its docs reworded by tools/paraphrase_docs.py (random variant)
#
# Offline only: MELLUM_KEY is unset. The locked test split is never used.
set -e
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
head_ref=${1:?usage: tools/rotating_blind.sh <head> [base]}
base_ref=${2:-origin/main}
heldout=${HELDOUT:-$root/../heldout-bench/bench_heldout}
jobs=${JOBS:-$(getconf _NPROCESSORS_ONLN)}
unset MELLUM_KEY MELLUM_URL
export PYTHONHASHSEED=0

tmp=$(mktemp -d "${TMPDIR:-/tmp}/rotating-blind.XXXXXX")
cleanup() {
  for w in "$tmp/gw_base" "$tmp/gw_head"; do [ -d "$w" ] && git worktree remove --force "$w" >/dev/null 2>&1 || true; done
  rm -rf "$tmp"
}
trap cleanup EXIT INT TERM

checkout() { # <ref> <dir> -> prints the gateway dir
  if [ "$1" = "." ]; then echo "$root"; return; fi
  git worktree add --detach --quiet "$2" "$1"
  echo "$2"
}
base_dir=$(checkout "$base_ref" "$tmp/gw_base")
head_dir=$(checkout "$head_ref" "$tmp/gw_head")

# seeds of 16 digits: fresh every run and never equal to a hand-picked seed
rnd() { python3 -c 'import secrets; print(10**15 + secrets.randbelow(9 * 10**15))'; }
s_synth=$(rnd); s_cred=$(rnd)
variant=$(python3 -c 'import secrets, sys; sys.path.insert(0, "tools"); import paraphrase_docs as p; print(secrets.choice(sorted(p.VARIANTS)))')

sets=""
python3 holdout_synth/gen.py --out "$tmp/synth" --seed "$s_synth" >/dev/null
python3 holdout_synth/validate.py "$tmp/synth" >/dev/null
sets="synth"

if [ -d "$heldout" ]; then
  python3 tools/mutate_creddata.py "$heldout" "$tmp/cred-mut" --seed "$s_cred" --only-blind >"$tmp/mut.log"
  python3 holdout_synth/validate.py "$tmp/cred-mut" --no-parse >/dev/null || { echo "mutated CredData labels do not line up" >&2; exit 1; }
  sets="$sets cred-mut"
else
  echo "note: $heldout not found, skipping cred-mut (set HELDOUT=...)" >&2
fi

# val split, same fixed-seed assignment as tools/split.py, built here so bench/splits is not touched
python3 - "$tmp/val" <<'PY'
import random, sys
from pathlib import Path
sys.path.insert(0, "tools")
dev, out = Path("bench/dev").resolve(), Path(sys.argv[1])
seed = 20261128  # tools/split.py SEED
repos = sorted(p.name.removesuffix(".labels.json") for p in dev.glob("*.labels.json"))
random.Random(seed).shuffle(repos)
n = len(repos)
out.mkdir(parents=True)
for r in repos[int(n * 0.6):int(n * 0.8)]:
    for p in (dev / r, dev / f"{r}.labels.json"):
        (out / p.name).symlink_to(p)
PY
python3 tools/paraphrase_docs.py "$tmp/val" "$tmp/val-para" --variant "$variant" >/dev/null
sets="$sets val-para"

score() { # <set> <gateway dir> <name>
  python3 organizers/score.py --bench "$tmp/$1" --gateway "python3 '$2/gateway/gateway.py'" --jobs "$jobs" \
    --report "$tmp/$1.$3.json" >/dev/null 2>"$tmp/$1.$3.log" || { tail -5 "$tmp/$1.$3.log" >&2; exit 1; }
}

echo "rotating blind: base=$base_ref head=$head_ref  seeds synth=$s_synth cred=$s_cred  paraphrase variant=$variant"
for s in $sets; do
  score "$s" "$base_dir" base
  score "$s" "$head_dir" head
done
python3 - "$tmp" $sets <<'PY'
import json, sys
tmp, sets = sys.argv[1], sys.argv[2:]
keys = [("score", "score"), ("recall_weighted", "recall"), ("decoy_precision", "precision"), ("integrity", "integrity")]
print(f"{'set':<10}" + "".join(f"{n:>28}" for _, n in keys))
for s in sets:
    b = json.load(open(f"{tmp}/{s}.base.json"))["summary"]
    h = json.load(open(f"{tmp}/{s}.head.json"))["summary"]
    cells = []
    for k, _ in keys:
        mul = 1 if k == "score" else 100
        d = (h[k] - b[k]) * mul
        cells.append(f"{b[k] * mul:8.2f} -> {h[k] * mul:7.2f} ({d:+6.2f})")
    print(f"{s:<10}" + "".join(f"{c:>28}" for c in cells))
PY
