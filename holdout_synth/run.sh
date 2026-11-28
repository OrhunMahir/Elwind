#!/bin/sh
# Regenerate the synthetic holdout set (fixed seed) and score a gateway on it, offline.
# usage: sh holdout_synth/run.sh [gateway-cmd] [seed]   default: "python3 gateway/gateway.py", seed 2026
set -e
cd "$(dirname "$0")/.."
gw=${1:-python3 gateway/gateway.py}
seed=${2:-2026}
rm -rf holdout_synth/out
python3 holdout_synth/gen.py --out holdout_synth/out --seed "$seed"
python3 holdout_synth/validate.py holdout_synth/out
mkdir -p results
python3 organizers/score.py --bench holdout_synth/out --gateway "$gw" --jobs 4 --report results/holdout.json >/dev/null 2>results/holdout.log
python3 holdout_synth/breakdown.py results/holdout.json holdout_synth/out
