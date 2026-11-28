"""Mellum2 layer against a fake server on 127.0.0.1 (no key, no real Mellum2 calls).

Checks on demo/sample_app, whose gray zone holds one candidate the rules mask and one they drop:
  all SECRET     -> both gray candidates masked (superset of rules)
  all SAFE       -> neither masked (subset of rules)
  HTTP 500       -> fail closed: same as all SECRET
  cut-off answer -> the unanswered candidate is masked
  empty answer   -> the batch is split and the halves asked (no blanket fail-closed for a whole batch)
  no server      -> circuit opens fast, the rules decide (same as --route)
and restore(sanitize(x)) == x every time. Probes are the fixture's own fake values, not dev data.

python3 tools/tests/test_mellum.py
"""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "demo" / "sample_app"
GW = ROOT / "gateway" / "gateway.py"
MODE = {"m": "secret"}
SIZES = []  # (mode, items per request) seen by the fake server
# probes: PW is gray (urlcred, unreliable bucket, rules mask it); HOST is masked by a confident host rule since
# rules v35 (internal DSN host), while the rules-dropped gray candidate (email span over it, 0.3) is still asked
PROBES = {"pw": "Wq7!vR2pLx9z", "host": "billing-db-01.corp.elwind-internal.net"}


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = body["messages"][0]["content"]
        nums = [int(n) for n in re.findall(r"(?m)^(\d+): \[", prompt)]
        m = MODE["m"]
        SIZES.append((m, len(nums)))
        if m == "error":
            self.send_response(500)
            self.end_headers()
            return
        if m == "empty_big" and len(nums) > 1:
            content = ""  # thinking ran out on a big batch; single items get an answer
            out = json.dumps({"choices": [{"message": {"content": content}}], "usage": {}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
            return
        if m == "empty_big":
            m = "safe"
        if m == "cut":
            nums = nums[:-1]  # last candidate gets no verdict, the others SAFE
        verdict = "SAFE" if m in ("safe", "cut") else "SECRET"
        content = "\n".join(f"{n}: {verdict}" for n in nums)
        out = json.dumps({"choices": [{"message": {"content": content}}],
                          "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def run(url, extra_args=()):
    tmp = Path(tempfile.mkdtemp())
    env = dict(os.environ, MELLUM_URL=url, MELLUM_KEY="fake-test-key", MELLUM_RETRIES="2",
               MELLUM_TRIP="2", GATEWAY_BUDGET_S="60", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
    t = time.monotonic()
    args = [sys.executable, str(GW), *extra_args, "sanitize", "--in", str(APP), "--out", str(tmp / "s"),
            "--map", str(tmp / "m.json")]
    subprocess.run(args, env=env, check=True, capture_output=True)
    dt = time.monotonic() - t
    subprocess.run([sys.executable, str(GW), "restore", "--in", str(tmp / "s"), "--out", str(tmp / "r"),
                    "--map", str(tmp / "m.json")], check=True, capture_output=True)
    for p in APP.rglob("*"):
        if p.is_file():
            assert (tmp / "r" / p.relative_to(APP)).read_bytes() == p.read_bytes(), f"restore differs: {p}"
    out = "".join(p.read_text(errors="replace") for p in sorted((tmp / "s").rglob("*")) if p.is_file())
    return {k for k, v in PROBES.items() if v not in out}, dt


def main():
    port = free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", port), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}"

    rules_only, _ = run(url, ["--route"])  # no --mellum: never calls the server
    res = {}
    for m in ("secret", "safe", "error", "cut", "empty_big"):
        MODE["m"] = m
        res[m], _ = run(url, ["--mellum"])
    srv.shutdown()
    down, dt = run(f"http://127.0.0.1:{free_port()}", ["--mellum"])  # nothing listens there

    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    check(rules_only == {"pw", "host"}, f"fixture: rules hide the password and the internal host ({sorted(rules_only)})")
    check(res["secret"] == {"pw", "host"}, "all SECRET hides the rules-dropped host too")
    check(res["safe"] == {"host"}, "all SAFE unhides the gray password, the confident host stays hidden")
    check(res["error"] == {"pw", "host"}, "HTTP 500 fails closed (everything asked is hidden)")
    check(res["cut"] - res["safe"], "cut-off answer: the unanswered candidate stays hidden")
    eb = [n for m, n in SIZES if m == "empty_big"]
    check(res["empty_big"] == res["safe"] and (max(eb) == 1 or eb.count(1) >= 2),
          f"empty answer on a batch: halves are asked, their verdicts count (request sizes {eb})")
    check(down == rules_only, "Mellum2 unreachable: rules decide")
    check(dt < 30, f"Mellum2 unreachable: circuit opens fast ({dt:.1f}s)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
