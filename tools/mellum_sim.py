"""Offline measurement of the Mellum2 layer against tools/mock_mellum.py (no key, no tokens spent).

    python3 tools/mellum_sim.py --split val --accuracy 1.0 0.85 --env MELLUM_MAX_QUESTIONS=300 --mock='--fail 0.2'

For every accuracy it starts the mock, runs organizers/score.py with `gateway.py --mellum`, and prints
score / recall / decoy precision plus what the layer would have cost with the real key (requests,
values asked, estimated tokens per repo). The first line is the rule-only score of the same split.
--speed compresses mock latency; with --scale-budget GATEWAY_BUDGET_S is divided by it too (--speed 1 = real time).
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import locked  # noqa: E402


def bench_of(split, judge=False):
    return locked.guard(split if "/" in split or split in ("tune", "val", "dev", "test")
                        else ROOT / "bench" / "splits" / split, judge)


def score(split, gateway, env, jobs, judge=False):
    bench = bench_of(split, judge)
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        rep = f.name
    cmd = [sys.executable, str(ROOT / "organizers/score.py"), "--bench", str(bench), "--gateway", gateway,
           "--jobs", str(jobs), "--report", rep]
    subprocess.run(cmd, env=env, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    d = json.load(open(rep))
    os.unlink(rep)
    return d


def line(label, d, usage=None):
    s = d["summary"]
    t = max(r["time"] for r in d["repos"])
    out = (f"{label:34} score {s['score']:6.2f}  recall {s['recall_weighted']:.4f}  "
           f"precision {s['decoy_precision']:.4f}  integrity {s['integrity']:.4f}  slowest {t:.1f}s")
    if usage is not None:
        n = s["repos"]
        items = sum(u.get("items", 0) for u in usage)
        tok = sum(u["prompt_tokens"] + u["completion_tokens"] for u in usage)
        vals = f", {items / n:.0f} values" if items else ""  # only if the usage log carries "items"
        out += f" | per repo {len(usage) / n:.1f} req{vals}, ~{tok / n / 1000:.1f}k tok"
    print(out, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="val", help="tune / val / dev, or a bench directory path (test: judge only)")
    ap.add_argument("--judge", action="store_true", help="judge only, with ELWIND_JUDGE=1: allow the locked test split")
    ap.add_argument("--accuracy", type=float, nargs="+", default=[1.0])
    ap.add_argument("--speed", type=float, default=200)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--env", nargs="*", default=[], help="extra KEY=VALUE for the gateway")
    ap.add_argument("--mock", default="", help="extra args for mock_mellum.py in one string, e.g. --mock='--fail 0.2'")
    ap.add_argument("--gw", default="gateway/gateway.py", help="gateway script to measure (e.g. an older copy)")
    ap.add_argument("--no-baseline", action="store_true")
    ap.add_argument("--scale-budget", action="store_true",
                    help="divide the 200 s budget by --speed too (time-realistic); default: budget not binding, "
                         "so MELLUM_MAX_VALUES is the only cap")
    a = ap.parse_args()
    bench_of(a.split, a.judge)  # refuse the locked split before anything starts
    base_env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM_", "GATEWAY_", "VG_"))}
    if not a.no_baseline:
        line("rules only", score(a.split, f"python3 {a.gw}", base_env, a.jobs, a.judge))
        line("--route (Mellum2 unreachable)", score(a.split, f"python3 {a.gw} --route", base_env, a.jobs, a.judge))
    for acc in a.accuracy:
        mock = subprocess.Popen([sys.executable, str(ROOT / "tools/mock_mellum.py"), "--port", str(a.port),
                                 "--accuracy", str(acc), "--speed", str(a.speed)] + shlex.split(a.mock),
                                cwd=ROOT, stdout=subprocess.PIPE, text=True)
        mock.stdout.readline()  # wait for the ready line
        usage_log = tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False).name
        env = dict(base_env, MELLUM_URL=f"http://127.0.0.1:{a.port}", MELLUM_KEY="mock",
                   MELLUM_USAGE_LOG=usage_log, GATEWAY_BUDGET_S=str(200 / a.speed if a.scale_budget else 200),
                   MELLUM_TOKS_PER_S=str(160 * a.speed))
        env.update(kv.split("=", 1) for kv in a.env)
        try:
            d = score(a.split, f"python3 {a.gw} --mellum", env, a.jobs, a.judge)
        finally:
            mock.terminate()
            mock.wait()
        usage = [json.loads(x) for x in open(usage_log)]
        os.unlink(usage_log)
        line(f"mock acc {acc} {' '.join(a.env)} {a.mock}".strip(), d, usage)
