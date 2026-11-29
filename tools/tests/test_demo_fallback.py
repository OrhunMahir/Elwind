"""Presenter page, offline fallback (key g): a live run that hangs on Mellum2 must not block the stage.

A local socket stands in for Mellum2 and never answers, so the live run waits. The fallback run of the same task
(rules only, local stand-in LLM) must come back while the live one still hangs, say it is the fallback, leak nothing,
and become the run that re-read and the vault talk to. A fake key and a local URL only: nothing reaches the real Mellum2.

python3 tools/tests/test_demo_fallback.py
"""
import json
import os
import socket
import subprocess
import sys
import threading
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


def main():
    trap = socket.socket()  # accepts, never answers: Mellum2 "slow"
    trap.bind(("127.0.0.1", 0))
    trap.listen(64)
    vport = free_port()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("MELLUM", "VG_", "CONTEXT_"))}
    env.update(NO_PROXY="127.0.0.1", no_proxy="127.0.0.1", MELLUM_KEY="test-not-a-key",
               MELLUM_URL=f"http://127.0.0.1:{trap.getsockname()[1]}")
    srv = subprocess.Popen([sys.executable, str(ROOT / "demo" / "elwind_view.py"), "--no-browser", "--port", str(vport)],
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://127.0.0.1:{vport}"
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    def post(path, body, timeout):
        req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        return json.loads(op.open(req, timeout=timeout).read())

    try:
        for _ in range(80):
            try:
                op.open(base + "/", timeout=2).read()
                break
            except OSError:
                time.sleep(0.25)
        else:
            raise SystemExit("FAIL server did not start")
        task = "Set the db password to Qx7mPa2Lw9rT and raise TIMEOUT in app/config.py to 30"
        def hang():
            try:
                post("/api/run", {"task": task}, 600)
            except OSError:
                pass  # the server stops at the end of the test

        live = threading.Thread(target=hang, daemon=True)
        live.start()
        time.sleep(2)
        t0 = time.monotonic()
        g = post("/api/run", {"task": task, "ghost": True}, 120)
        dt = time.monotonic() - t0
        check(live.is_alive(), "the live run is still waiting on the silent Mellum2")
        check(dt < 60, f"the fallback answered while it waits ({dt:.1f} s)")
        check(g.get("ghost") is True and g.get("live") is False, "the fallback says it is the fallback, not live")
        check(g.get("leaked") == [] and g.get("protected", 0) > 0, f"fallback: {g.get('protected')} protected, 0 leaked")
        typed = [s["t"] for s in g["task_left"] if s.get("ph")]
        check("Qx7mPa2Lw9rT" in typed, "the typed password is masked in the fallback too")
        check(g.get("restored_ok") is True, "the fallback edit is restored")
        rr = post("/api/reread", {}, 60)
        check(not rr.get("error") and rr.get("leaked") == [], "re-read talks to the fallback run, not the hung one")
        proof = json.loads(op.open(base + "/api/proof", timeout=60).read())
        check(proof.get("source") == "rehearsal", "Proof shows the fallback run (router offline)")
    finally:
        srv.terminate()
        srv.wait()
        trap.close()
    print("demo fallback ok" if ok else "demo fallback FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
