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
    env = dict(os.environ, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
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
    finally:
        srv.terminate()
        srv.wait()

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
    after = {p: p.read_bytes() for p in APP.rglob("*") if p.is_file()}
    check(after == before, "demo/sample_app untouched (works on a copy)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
