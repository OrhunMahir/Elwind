"""Token cap of tools/mellum_cache.py, against the fake Mellum2 (tools/mock_mellum.py) on 127.0.0.1. No key.

The proxy sits in front of the mock as in tools/mellum_score.sh, and the gateway scores bench/dev sample 5,
seed 1 through it:
  no cap      -> nothing refused (reference token count)
  cap < that  -> requests past the cap are not sent, spent tokens stay <= cap, the run still finishes
                 and scores at least the rules-only score (refused = Mellum2 unreachable = rules decide)

python3 tools/tests/test_mellum_cap.py
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def score(gateway, env):
    rep = Path(tempfile.mkdtemp()) / "r.json"
    subprocess.run([sys.executable, "organizers/score.py", "--bench", "bench/dev", "--sample", "5", "--seed", "1",
                    "--jobs", "2", "--gateway", gateway, "--report", str(rep)], cwd=ROOT, env=env, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return json.loads(rep.read_text())["summary"]["score"]


def run(mock_port, cap):
    tmp = Path(tempfile.mkdtemp())
    usage, port_file = tmp / "usage.jsonl", tmp / "port"
    usage.touch()
    proxy = subprocess.Popen([sys.executable, "tools/mellum_cache.py", "--cache", str(tmp / "cache"),
                              "--usage", str(usage), "--port-file", str(port_file), "--token-cap", str(cap),
                              "--upstream", f"http://127.0.0.1:{mock_port}"], cwd=ROOT)
    for _ in range(100):
        if port_file.exists() and port_file.read_text():
            break
        time.sleep(0.05)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM_", "GATEWAY_", "VG_", "CONTEXT_"))}
    env.update(MELLUM_URL=f"http://127.0.0.1:{port_file.read_text()}", MELLUM_KEY="fake-test-key",
               MELLUM_RETRIES="3", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
    s = score("python3 gateway/gateway.py --mellum", env)
    proxy.terminate()
    proxy.wait()
    rows = [json.loads(x) for x in usage.read_text().splitlines()]
    spent = sum(r.get("prompt_tokens", 0) + r.get("completion_tokens", 0) for r in rows)
    return s, spent, sum(1 for r in rows if r.get("capped")), sum(1 for r in rows if "prompt_tokens" in r)


def main():
    port = free_port()
    mock = subprocess.Popen([sys.executable, "tools/mock_mellum.py", "--port", str(port), "--speed", "200"],
                            cwd=ROOT, stdout=subprocess.PIPE, text=True)
    mock.stdout.readline()  # ready line
    try:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM_", "GATEWAY_", "VG_", "CONTEXT_"))}
        rules = score("python3 gateway/gateway.py --route", env)
        free_s, free_t, free_c, free_r = run(port, 0)
        cap = 18000
        cap_s, cap_t, cap_c, cap_r = run(port, cap)
    finally:
        mock.terminate()
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    print(f"rules only {rules}; no cap: score {free_s}, {free_r} requests, {free_t} tokens; "
          f"cap {cap}: score {cap_s}, {cap_r} requests, {cap_t} tokens, {cap_c} refused")
    check(free_c == 0 and free_t > cap, f"no cap: nothing refused, and the run needs more than {cap} tokens")
    check(cap_c > 0, "cap: some requests were not sent")
    check(cap_t <= cap, f"cap: spent {cap_t} <= {cap}")
    check(cap_s >= rules, f"cap: refused requests leave the rules' decision ({cap_s} >= rules only {rules})")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
