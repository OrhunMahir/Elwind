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
        if "Elwind" not in page or "__PROOF_ONLY__" in page or "const PROOF_ONLY = true" not in page:
            fail.append("page not served as the Proof tab")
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
        # who decided: one row per value (two rules on one value merge), the gray zone stays masked offline
        rows = r.get("decisions") or []
        routes = [d["route"] for d in rows]
        if routes.count("mask") < 4 or "ask" not in routes:
            fail.append(f"decision rows: {routes}")
        if len({(d["start"], d["end"]) for d in rows}) != len(rows):
            fail.append("the same value appears twice in the decision table")
        if any(d["route"] == "ask" and (d.get("decided") != "offline" or not d["ph"]) for d in rows):
            fail.append("gray zone offline: must be the rules' decision and masked")
        if any(d["route"] in ("mask", "ask") and not d["ph"] for d in rows):
            fail.append("a masked row has no placeholder")
        if any(len(d["preview"]) > 9 or "sk_live_4eC3" in d["preview"] for d in rows):
            fail.append("the decision table shows more than a preview of a value")
        stripe = [d for d in rows if d["ph"] and "known" in d["kinds"]]
        if not stripe or stripe[0]["score"] < 0.9:
            fail.append("Stripe key row missing or not merged with its highest score")
        proof = json.loads(op.open(base + "/api/proof", timeout=60).read())
        if proof.get("source") != "offline" or proof.get("leaked") or not proof.get("decisions"):
            fail.append("/api/proof (the sample, offline) malformed")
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
    # in-process: oversized paste refused (not cut), overlap rows show no characters, typed placeholders
    sys.path.insert(0, str(ROOT / "demo"))
    import pitch_panel  # noqa: PLC0415
    import elwind_view  # noqa: PLC0415
    code, body, _ = pitch_panel.post_mask(json.dumps({"text": "x" * (pitch_panel.MAX_INPUT + 1)}).encode(), 10)
    if code != 413:
        fail.append(f"oversized paste gave {code}, not 413")
    left, right = elwind_view.segments("keep <SECRET_9> and <SECRET_1>", "keep <SECRET_9> and <SECRET_1>",
                                       {"<SECRET_1>": "hunter2pass"}, {})
    if [x.get("ph") for x in left if x.get("ph")] != ["<SECRET_1>"]:
        fail.append(f"typed placeholder not in the mapping counted as protected: {left}")
    for f in fail:
        print("FAIL:", f)
    if fail:
        sys.exit(1)
    print("pitch panel ok")


if __name__ == "__main__":
    main()
