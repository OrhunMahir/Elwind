#!/bin/sh
# usage: tools/run.sh <split> <label> [extra gateway args]   -> prints summary line, appends to results/history.tsv
split=$1; label=$2; shift 2
out=results/${label}_${split}.json
python3 organizers/score.py --bench bench/splits/$split --gateway "python3 gateway/gateway.py $*" --jobs 8 --report $out >/dev/null 2>results/last.log || { tail -5 results/last.log; exit 1; }
python3 - "$out" "$split" "$label" <<'PY'
import json,sys,datetime
d=json.load(open(sys.argv[1]))['summary']
line=f"{datetime.datetime.now():%m-%d %H:%M}\t{sys.argv[3]}\t{sys.argv[2]}\t{d['score']}\t{d['recall_weighted']}\t{d['decoy_precision']}\t{d['integrity']}"
print(line.replace('\t','  '))
open('results/history.tsv','a').write(line+'\n')
PY
