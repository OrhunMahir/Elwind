"""Replay the recorded answers of an earlier real Mellum2 run, offline (no key, no tokens).

    python3 tools/mellum_replay.py --cache results/mellum_cache --bench results/final18 [--gw gateway/gateway.py]

Starts a server on 127.0.0.1 that answers each request from the cache tools/mellum_cache.py wrote during
the real run, and scores the bench with `gateway.py --mellum` against it. The same commit and the same
repos reproduce the real run's score; another gateway (--gw) shows what that run would have scored with
it, as long as it asks the same questions. A request that is not in the cache gets an empty answer, like
an answer whose thinking used up max_tokens (the real run does not cache those): the gateway splits the
batch or fails closed, as it did then.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

EMPTY = json.dumps({"choices": [{"index": 0, "finish_reason": "length", "message": {"role": "assistant", "content": ""}}],
                    "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}).encode()


def serve(cache: Path, cache_key, stats):
    class Replay(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            entry = cache / (cache_key(self.path, body) + ".json")
            hit = entry.exists()
            with stats["lock"]:
                stats["hit" if hit else "miss"] += 1
            payload = entry.read_bytes() if hit else EMPTY
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Replay)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, required=True, help="directory of <cache key>.json answers")
    ap.add_argument("--bench", type=Path, required=True)
    ap.add_argument("--gw", default=str(ROOT / "gateway/gateway.py"))
    ap.add_argument("--tools", type=Path, default=ROOT / "tools", help="where mellum_cache.py and locked.py live")
    ap.add_argument("--scorer", type=Path, default=ROOT / "organizers/score.py")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--env", nargs="*", default=[], help="extra KEY=VALUE for the gateway")
    a = ap.parse_args()
    sys.path.insert(0, str(a.tools))
    import locked  # noqa: E402
    from mellum_cache import cache_key  # noqa: E402
    locked.guard(a.bench, False)  # never the locked test split
    stats = {"hit": 0, "miss": 0, "lock": threading.Lock()}
    srv = serve(a.cache, cache_key, stats)
    rep = a.report or Path(tempfile.NamedTemporaryFile(suffix=".json", delete=False).name)
    gwlog = tempfile.NamedTemporaryFile(suffix=".log", delete=False).name
    env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM_", "GATEWAY_", "VG_", "CONTEXT_"))}
    env.update(MELLUM_URL=f"http://127.0.0.1:{srv.server_address[1]}", MELLUM_KEY="replay", MELLUM_LOG=gwlog,
               NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
    env.update(kv.split("=", 1) for kv in a.env)
    subprocess.run([sys.executable, str(a.scorer), "--bench", str(a.bench), "--jobs", str(a.jobs),
                    "--gateway", f"{sys.executable} {a.gw} --mellum", "--report", str(rep)],
                   env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    srv.shutdown()
    d = json.loads(rep.read_text())
    s = d["summary"]
    secrets = [x for r in d["repos"] for x in r["secrets"]]
    decoys = [x for r in d["repos"] for x in r["decoys_intact"]]
    tally = collections.Counter()
    for line in open(gwlog, errors="replace"):
        if line.startswith("[elwind] mellum verdicts "):
            for k, n in json.loads(line[len("[elwind] mellum verdicts "):]).items():
                tally[k.rsplit("|", 1)[-1]] += n
    print(f"score {s['score']:.2f}  recall {s['recall_weighted']:.4f}  precision {s['decoy_precision']:.4f}  "
          f"integrity {s['integrity']:.4f}  leaked {sum(1 for x in secrets if x['leaked'])}/{len(secrets)}  "
          f"damaged {sum(1 for x in decoys if not x)}/{len(decoys)}  failed {len(s['failed_repos'])}")
    print(f"requests answered from the cache {stats['hit']}, not in the cache {stats['miss']} | verdicts {dict(tally)}")
