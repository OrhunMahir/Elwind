"""Pitch panel backend, offline: masks the sample app, no real value in the output, exact round trip,
the score table loads, and a MELLUM_KEY in the parent environment never reaches the gateway child.

python3 tools/tests/test_pitch_panel.py
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    # a fake key and an unroutable URL: if the panel let either through, sanitize would try Mellum2 and stall
    env = dict(os.environ, MELLUM_KEY="test-not-a-key", MELLUM_URL="http://127.0.0.1:9", VG_MELLUM="1",
               NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
    srv = subprocess.Popen([sys.executable, str(ROOT / "demo" / "pitch_panel.py"), "--no-browser", "--port", str(port)],
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://127.0.0.1:{port}"
    fail = []
    try:
        for _ in range(50):
            try:
                page = op.open(base + "/", timeout=2).read().decode()
                break
            except OSError:
                time.sleep(0.2)
        else:
            sys.exit("FAIL: panel did not start")
        if "Elwind pitch panel" not in page:
            fail.append("page title missing")
        scores = json.loads(op.open(base + "/api/scores", timeout=5).read())
        if not scores["rows"] or len(scores["columns"]) != 3:
            fail.append("score table malformed")
        sample = json.loads(op.open(base + "/api/sample", timeout=5).read())
        req = urllib.request.Request(base + "/api/mask", json.dumps(sample).encode(),
                                     {"Content-Type": "application/json"})
        r = json.loads(op.open(req, timeout=60).read())
        if r.get("error"):
            sys.exit(f"FAIL: {r['error']}")
        if r["placeholders"] < 4:
            fail.append(f"only {r['placeholders']} values masked in the sample app")
        if r["leaked"]:
            fail.append("a real value is in the masked output")
        if not r["roundtrip_ok"]:
            fail.append("restore round trip differs")
        for v in ("sk_live_4eC39HqLyjWDarjtT1zdp7dcPq", "Wq7!vR2pLx9z", "10.42.7.19"):
            if v in r["masked"]:
                fail.append(f"{v[:4]}... not masked")
        if "3f2c9e1a7b" not in r["masked"]:
            fail.append("BUILD_SHA (a decoy) was masked")
        bad = urllib.request.Request(base + "/api/mask", b"{}", {"Content-Type": "application/json",
                                                                "Origin": "http://evil.example"})
        try:
            op.open(bad, timeout=5)
            fail.append("foreign Origin accepted")
        except urllib.error.HTTPError as e:
            if e.code != 403:
                fail.append(f"foreign Origin gave {e.code}")
    finally:
        srv.terminate()
        srv.wait(5)
    for f in fail:
        print("FAIL:", f)
    if fail:
        sys.exit(1)
    print("pitch panel ok")


if __name__ == "__main__":
    main()
