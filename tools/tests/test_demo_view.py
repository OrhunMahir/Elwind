"""Demo page backend in rehearsal mode (--fake: local stand-in LLM, no key, no network).

Checks one run of the default task on demo/sample_app: secrets found, none of their real values in the
request to the LLM, the edit restored with the real typed password, and the sample app left untouched.

python3 tools/tests/test_demo_view.py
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
APP = ROOT / "demo" / "sample_app"


def main():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    before = {p: p.read_bytes() for p in APP.rglob("*") if p.is_file()}
    # rehearsal must not reach Mellum2 even with a key and VG_MELLUM=1 around: a listening socket stands in for
    # the endpoint, and any connection to it is a failure (the page and the Proof path run in one process now)
    trap = socket.socket()
    trap.bind(("127.0.0.1", 0))
    trap.listen(8)
    trap.settimeout(0.2)
    env = dict(os.environ, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1", MELLUM_KEY="test-not-a-key",
               MELLUM_URL=f"http://127.0.0.1:{trap.getsockname()[1]}", VG_MELLUM="1", CONTEXT_MELLUM="1")
    srv = subprocess.Popen([sys.executable, str(ROOT / "demo" / "elwind_view.py"), "--fake", "--no-browser",
                            "--port", str(port)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        base = f"http://127.0.0.1:{port}"
        for _ in range(50):
            try:
                page = opener.open(base + "/", timeout=2).read().decode()
                break
            except OSError:
                time.sleep(0.2)
        else:
            raise SystemExit("FAIL server did not start")
        req = urllib.request.Request(base + "/api/run", b"{}", {"Content-Type": "application/json"})
        d = json.loads(opener.open(req, timeout=120).read())
        try:
            opener.open(urllib.request.Request(base + "/api/reveal", b'{"ph": "<SECRET_999>"}'), timeout=30)
            bad_reveal = 200
        except urllib.error.HTTPError as e:
            bad_reveal = e.code
        try:
            opener.open(urllib.request.Request(base + "/api/copy", b'{"ph": "<SECRET_1>"}'), timeout=30)
            copy_code = 200
        except urllib.error.HTTPError as e:
            copy_code = e.code
        foreign = []
        for hdrs in ({"Host": "evil.example"}, {"Origin": "http://evil.example"}):
            try:
                opener.open(urllib.request.Request(base + "/api/reveal", b'{"ph": "<SECRET_1>"}', hdrs), timeout=30)
                foreign.append(200)
            except urllib.error.HTTPError as e:
                foreign.append(e.code)
        rr = json.loads(opener.open(urllib.request.Request(base + "/api/reread", b"{}"), timeout=120).read())
        proof = json.loads(opener.open(base + "/api/proof", timeout=60).read())
        orig = json.loads(opener.open(base + "/api/original", timeout=10).read())
        sample = json.loads(opener.open(base + "/api/sample", timeout=10).read())
        mreq = urllib.request.Request(base + "/api/mask", json.dumps(sample).encode(), {"Content-Type": "application/json"})
        masked = json.loads(opener.open(mreq, timeout=60).read())
        scores = json.loads(opener.open(base + "/api/scores", timeout=10).read())
        info = json.loads(opener.open(base + "/api/info", timeout=10).read())
    finally:
        srv.terminate()
        srv.wait()
    try:
        trap.accept()
        reached = True
    except OSError:
        reached = False
    trap.close()

    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    check("__DEFAULT_TASK__" not in page and "Elwind" in page, "page served with the default task filled in")
    check(not d.get("error"), f"run without error ({d.get('error')})")
    check(d.get("protected", 0) >= 5, f"secrets protected in the request: {d.get('protected')}")
    check(d.get("leaked") == [], "no real value found in the request to the LLM")
    check("<SECRET_" in json.dumps(d.get("task_right")), "typed password masked in the task")
    check(d.get("restored_ok") is True, "edit written back and restored")
    added = "\n".join(x["t"] for x in d.get("diff", []) if x.get("k") == "+")
    check("Zt8kq2Lmv0pQ" in added and "TIMEOUT = 30" in added, "diff has the real typed password and TIMEOUT 30")
    check(copy_code == 403, "copy refused without a confirmed reveal")
    check(foreign == [403, 403], f"other sites refused: foreign Host and foreign Origin ({foreign})")
    check(bad_reveal == 403, "vault reveal refuses a placeholder that is not in the vault")
    check(not rr.get("error") and rr.get("leaked") == [] and rr.get("hits", 0) >= 5,
          f"turn 2 re-read: only placeholders ({rr.get('hits')} placeholders, leaked {rr.get('leaked')})")
    check("Zt8kq2Lmv0pQ" not in json.dumps([[x for x in r[1]] for r in rr.get("rows", [])]),
          "turn 2 re-read: the new password is masked too")
    check(not reached, "rehearsal never connects to the Mellum2 URL (key and VG_MELLUM=1 set)")
    check(d.get("live") is False and d.get("mellum_tokens") == 0 and d.get("llm_tokens") == 0, "rehearsal spends 0 tokens")
    check(info.get("live") is False and "test-not-a-key" not in json.dumps(info), "info: rehearsal, no key in it")
    check(d.get("after") and d.get("changed"), f"run returns the restored file and its changed lines ({d.get('changed')})")
    run_ph = {s["ph"] for f in d.get("files", []) for r in f["rows"] for s in r[1] if s.get("ph")}
    check(proof.get("source") == "rehearsal" and {s["ph"] for s in proof.get("spans", [])} == run_ph,
          "Proof tab shows the run the Live demo just did (same placeholders)")
    check(proof.get("leaked") == 0 and proof.get("roundtrip_ok") is True and proof.get("decisions"),
          "Proof: 0 leaked, exact round trip, decision rows")
    check(orig.get("path") == "app/config.py" and "STRIPE_KEY" in orig.get("text", ""), "original file for step 1")
    check(not masked.get("error") and masked.get("placeholders", 0) >= 4, "paste-your-own masking in the same server")
    check(len(scores.get("columns", [])) == 3, "scores served")
    check("const PROOF_ONLY = false" in page, "page served with both tabs")
    after = {p: p.read_bytes() for p in APP.rglob("*") if p.is_file()}
    check(after == before, "demo/sample_app untouched (works on a copy)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
