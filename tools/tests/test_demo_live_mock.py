"""Presenter page, live path, against the fake Mellum2 endpoint (tools/mock_mellum.py on 127.0.0.1; no key, no tokens).

Checks what the Proof tab shows after a live run: the decisions come from the run the Live demo just did
(same placeholders), the gray-zone row carries Mellum2's real answer (SECRET/SAFE/...), the token count is the
measured one, and the Proof path (/api/mask) still works offline in the same process. A fake key and a local URL
only: nothing can reach the real Mellum2.

python3 tools/tests/test_demo_live_mock.py
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def wait(op, url):
    for _ in range(80):
        try:
            return op.open(url, timeout=2).read()
        except OSError:
            time.sleep(0.25)
    raise SystemExit(f"FAIL {url} did not start")


def main():
    mport, vport = free_port(), free_port()
    base_env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM", "VG_", "CONTEXT_"))}
    base_env.update(NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
    mock = subprocess.Popen([sys.executable, str(ROOT / "tools" / "mock_mellum.py"), "--port", str(mport),
                             "--labels", str(ROOT / "bench" / "dev"), "--speed", "50"],
                            env=base_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    env = dict(base_env, MELLUM_URL=f"http://127.0.0.1:{mport}", MELLUM_KEY="mock-not-a-key")
    srv = subprocess.Popen([sys.executable, str(ROOT / "demo" / "elwind_view.py"), "--no-browser", "--port", str(vport)],
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://127.0.0.1:{vport}"
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    try:
        wait(op, base + "/")
        info = json.loads(op.open(base + "/api/info", timeout=5).read())
        check(info.get("live") is True and info.get("key") is True, "info: live mode with a key")
        check("mock-not-a-key" not in json.dumps(info), "info does not carry the key")
        before = json.loads(op.open(base + "/api/proof", timeout=60).read())
        check(before.get("source") == "offline", f"Proof before any run: the sample, offline ({before.get('source')})")
        run = json.loads(op.open(urllib.request.Request(base + "/api/run", b"{}", {"Content-Type": "application/json"}),
                                 timeout=180).read())
        check(not run.get("leaked"), "live run: no real value in the request")
        check(run.get("live") is True, "live run: the gateway ran with Mellum2 (the mock)")
        check(run.get("mellum_tokens", 0) > 0, f"live run: measured Mellum2 tokens ({run.get('mellum_tokens')})")
        pr = json.loads(op.open(base + "/api/proof", timeout=60).read())
        check(pr.get("source") == "live", f"Proof after the run: from the live run ({pr.get('source')})")
        asked = [d for d in pr.get("decisions", []) if d["route"] == "ask"]
        check(asked and all(d.get("decided") in ("SECRET", "SAFE", "UNSURE", "none", "not_asked") for d in asked),
              f"gray-zone rows carry Mellum2's answer ({[d.get('decided') for d in asked]})")
        run_ph = {s["ph"] for f in run["files"] for r in f["rows"] for s in r[1] if s.get("ph")}
        check({s["ph"] for s in pr["spans"]} <= run_ph, "Proof uses the live run's placeholders")
        check(pr.get("mellum_tokens") == run.get("mellum_tokens"), "Proof shows the run's token count")
        check(pr.get("leaked") == 0 and pr.get("roundtrip_ok") is True, "Proof: 0 leaked, exact round trip")
        dump = json.dumps(pr["decisions"])
        for v in ("sk_live_4eC39HqLyjWDarjtT1zdp7dcPq", "Wq7!vR2pLx9z", "lena.hoffmann@gmail.com"):
            check(v not in dump, f"decision table shows only a preview of {v[:4]}...")
        sample = json.loads(op.open(base + "/api/sample", timeout=5).read())
        req = urllib.request.Request(base + "/api/mask", json.dumps(sample).encode(), {"Content-Type": "application/json"})
        t0 = time.monotonic()
        m = json.loads(op.open(req, timeout=60).read())
        check(not m.get("error") and m.get("source") == "offline", "paste-your-own masks offline in the live server")
        check(time.monotonic() - t0 < 30 and all(d.get("decided") in (None, "offline") for d in m["decisions"]),
              "paste-your-own never asks Mellum2 (router offline)")
    finally:
        srv.terminate()
        mock.terminate()
        srv.wait(5)
        mock.wait(5)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
